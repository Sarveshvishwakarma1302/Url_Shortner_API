"""Short URL creation, redirect, and management endpoints.

Original MERN equivalents:
    - BACKEND/src/routes/short_url.route.js
    - BACKEND/src/controller/short_url.controller.js

    POST /api/create -> create_short_url   (unchanged path/method/response
                                              shape: {"shortUrl": "..."})
    GET  /:id         -> redirect          (unchanged — top-level route,
                                              NOT under /api, exactly like
                                              the original `app.get("/:id", ...)`
                                              in app.js)

Two separate APIRouter instances are exported because the redirect route
lives at the application ROOT (`/{short_code}`), not under `/api` — same
split as the original, where `redirectFromShortUrl` was wired directly
on the Express `app` object rather than through the `/api` router.
`redirect_router` MUST be registered LAST in main.py (Step 14), after
every other router, since `/{short_code}` is a catch-all pattern that
would otherwise shadow more specific routes registered after it.

New, additive endpoints (URL_SHORTENER_FEATURES): PATCH/DELETE
/api/urls/{id}, GET /api/urls/{short_code}/analytics,
GET /api/urls/{short_code}/qr.
"""

import io
import uuid

import qrcode
from fastapi import APIRouter, Depends, Request, Response

from app.core.config import Settings, get_settings
from app.core.dependencies import get_current_user, get_optional_user, get_short_url_service
from app.models.user import User
from app.schemas.short_url import (
    ClickEventItem,
    ClicksByDay,
    ShortUrlAnalytics,
    ShortUrlCreateRequest,
    ShortUrlCreateResponse,
    ShortUrlItem,
    ShortUrlUpdateRequest,
)
from app.services.short_url_service import ShortUrlService

api_router = APIRouter(prefix="/api", tags=["short_urls"])
redirect_router = APIRouter(tags=["redirect"])


@api_router.post("/create", response_model=ShortUrlCreateResponse)
async def create_short_url(
    body: ShortUrlCreateRequest,
    current_user: User | None = Depends(get_optional_user),
    short_url_service: ShortUrlService = Depends(get_short_url_service),
    settings: Settings = Depends(get_settings),
) -> ShortUrlCreateResponse:
    """Original: `createShortUrl` controller.

    Preserves the exact original branching: authenticated callers (via
    the original global `attachUser` middleware, now `get_optional_user`)
    may supply a custom `slug`; anonymous callers always get a
    random code and cannot set a slug — same as the original, which
    only read `data.slug` inside the `if(req.user)` branch.
    """
    if current_user:
        code = await short_url_service.create_for_user(body.url, current_user.id, body.slug)
    else:
        code = await short_url_service.create_anonymous(body.url)
    # Original: `res.status(200).json({shortUrl: process.env.APP_URL + shortUrl})`
    return ShortUrlCreateResponse(shortUrl=f"{settings.APP_URL}{code}")


@redirect_router.get("/{short_code}")
async def redirect_short_url(
    short_code: str,
    request: Request,
    short_url_service: ShortUrlService = Depends(get_short_url_service),
) -> Response:
    """Original: `redirectFromShortUrl`, mounted at the app root as
    `app.get("/:id", ...)` — reproduced here as `/{short_code}` on
    `redirect_router`, registered last in main.py for the reason
    explained in the module docstring.

    Bug fixed (flagging, see short_url_service docstring for detail):
    original threw a generic Error on not-found, which serialized as a
    500; this correctly returns 404 via NotFoundError. Uses a genuine
    302 redirect (Starlette's `RedirectResponse`), matching Express's
    default `res.redirect()` status code.

    New (usage statistics): passes best-effort IP/user-agent/referrer
    through to the service so a `ClickEvent` row can be recorded. IP is
    taken from `X-Forwarded-For` first (correct behind a reverse proxy/
    load balancer) falling back to the direct client address.
    """
    from starlette.responses import RedirectResponse

    forwarded_for = request.headers.get("x-forwarded-for")
    ip_address = (
        forwarded_for.split(",")[0].strip()
        if forwarded_for
        else (request.client.host if request.client else None)
    )

    full_url = await short_url_service.resolve_and_record_click(
        short_code,
        ip_address=ip_address,
        user_agent=request.headers.get("user-agent"),
        referrer=request.headers.get("referer"),
    )
    return RedirectResponse(url=full_url, status_code=302)


# -----------------------------------------------------------------
# New: update / delete (no MERN equivalent — original had no update
# endpoint, and the only "delete" mentioned in your feature list was
# never implemented in the original code either)
# -----------------------------------------------------------------
@api_router.patch("/urls/{short_url_id}", response_model=ShortUrlItem)
async def update_short_url(
    short_url_id: uuid.UUID,
    body: ShortUrlUpdateRequest,
    current_user: User = Depends(get_current_user),
    short_url_service: ShortUrlService = Depends(get_short_url_service),
) -> ShortUrlItem:
    updated = await short_url_service.update_url(
        short_url_id,
        current_user.id,
        full_url=body.full_url,
        is_active=body.is_active,
        expires_at=body.expires_at,
    )
    return ShortUrlItem.model_validate(updated)


@api_router.delete("/urls/{short_url_id}", status_code=204)
async def delete_short_url(
    short_url_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    short_url_service: ShortUrlService = Depends(get_short_url_service),
) -> None:
    await short_url_service.delete_url(short_url_id, current_user.id)


# -----------------------------------------------------------------
# New: analytics (URL_SHORTENER_FEATURES)
# -----------------------------------------------------------------
@api_router.get("/urls/{short_code}/analytics", response_model=ShortUrlAnalytics)
async def get_short_url_analytics(
    short_code: str,
    current_user: User = Depends(get_current_user),
    short_url_service: ShortUrlService = Depends(get_short_url_service),
) -> ShortUrlAnalytics:
    """New (expanded): now returns real usage statistics — a recent-
    clicks list and a clicks-per-day series — on top of the original
    running `clicks` total. See ShortUrlService.get_analytics.
    """
    data = await short_url_service.get_analytics(short_code, current_user.id)
    short_url = data["short_url"]
    return ShortUrlAnalytics(
        short_code=short_url.short_code,
        total_clicks=short_url.clicks,
        created_at=short_url.created_at,
        last_updated_at=short_url.updated_at,
        recent_clicks=[ClickEventItem.model_validate(e) for e in data["recent_clicks"]],
        clicks_by_day=[
            ClicksByDay(day=day, count=count) for day, count in data["clicks_by_day"]
        ],
    )


# -----------------------------------------------------------------
# New: QR code generation (optional, per URL_SHORTENER_FEATURES)
# -----------------------------------------------------------------
@api_router.get("/urls/{short_code}/qr")
async def get_short_url_qr(
    short_code: str,
    short_url_service: ShortUrlService = Depends(get_short_url_service),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Generates a PNG QR code for the short URL on the fly (not stored).

    Publicly accessible (no auth) since the short URL itself is already
    public once shared — matches the original app's stance that short
    codes are not secret.
    """
    await short_url_service.get_public(short_code)
    img = qrcode.make(f"{settings.APP_URL}{short_code}")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")
