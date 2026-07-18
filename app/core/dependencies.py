"""Dependency injection: DB sessions, repositories, services, and auth guards.

Original MERN equivalents:
    - BACKEND/src/middleware/auth.middleware.js (`authMiddleware`)
        -> get_current_user   (hard/required auth — 401 if missing/invalid)
    - BACKEND/src/utils/attachUser.js (`attachUser`)
        -> get_optional_user  (soft/optional auth — never rejects, just
                                 leaves the user unset on any failure)

Both originals shared the same decode+lookup logic and only differed in
whether failure blocked the request; the same relationship is preserved
here, with the shared logic factored into `_decode_and_load_user` (DRY,
per instructions) instead of being duplicated across two near-identical
functions.

Bug fixed (flagging, not silent): the original `authMiddleware` returned
`res.status(401).json({message:"Unauthorized", error})` on a decode
failure — leaking the raw JWT error object (potentially including stack
traces) to the client. This version returns only a generic "Unauthorized"
message, which is the correct security practice and matches what the
*success-path* 401 already did for a missing token.
"""

import uuid
from collections.abc import AsyncGenerator

from fastapi import Cookie, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.models.user import User
from app.repositories.click_event_repository import ClickEventRepository
from app.repositories.short_url_repository import ShortUrlRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.short_url_service import ShortUrlService

# ---------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------
async def get_user_repository(db: AsyncSession = Depends(get_db)) -> UserRepository:
    return UserRepository(db)


async def get_short_url_repository(db: AsyncSession = Depends(get_db)) -> ShortUrlRepository:
    return ShortUrlRepository(db)


async def get_click_event_repository(db: AsyncSession = Depends(get_db)) -> ClickEventRepository:
    return ClickEventRepository(db)


# ---------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------
async def get_auth_service(
    user_repository: UserRepository = Depends(get_user_repository),
) -> AuthService:
    return AuthService(user_repository)


async def get_short_url_service(
    short_url_repository: ShortUrlRepository = Depends(get_short_url_repository),
    click_event_repository: ClickEventRepository = Depends(get_click_event_repository),
) -> ShortUrlService:
    return ShortUrlService(short_url_repository, click_event_repository)


# ---------------------------------------------------------------------
# Auth guards
# ---------------------------------------------------------------------
async def _decode_and_load_user(
    token: str | None, user_repository: UserRepository
) -> User | None:
    """Shared decode+lookup logic used by both auth guards below.

    Returns None for ANY failure mode (no token, invalid/expired token,
    user no longer exists) rather than raising — callers decide whether
    that's acceptable (optional auth) or an error (required auth).
    """
    if not token:
        return None
    try:
        user_id: uuid.UUID = decode_access_token(token)
    except UnauthorizedError:
        return None
    return await user_repository.get_by_id(user_id)


_settings = get_settings()


async def get_optional_user(
    accessToken: str | None = Cookie(default=None, alias=_settings.ACCESS_COOKIE_NAME),
    user_repository: UserRepository = Depends(get_user_repository),
) -> User | None:
    """Original: `attachUser` middleware (applied globally in app.js).

    Never raises. Used by endpoints like POST /api/create, which behave
    differently for logged-in vs. anonymous callers but don't require
    login.
    """
    return await _decode_and_load_user(accessToken, user_repository)


async def get_current_user(
    accessToken: str | None = Cookie(default=None, alias=_settings.ACCESS_COOKIE_NAME),
    user_repository: UserRepository = Depends(get_user_repository),
) -> User:
    """Original: `authMiddleware` (applied per-route: /api/auth/me,
    /api/user/urls).

    Raises UnauthorizedError (-> HTTP 401 via the global exception
    handler, Step 11/14) on any failure, matching the original's
    behavior of rejecting the request outright.
    """
    user = await _decode_and_load_user(accessToken, user_repository)
    if not user:
        raise UnauthorizedError("Unauthorized")
    return user


def require_role(*allowed_roles: str):
    """New: role-based access scaffold (confirmed scope — field exists,
    no endpoint uses this yet). Usage once needed:
        Depends(require_role("admin"))
    """

    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            from app.core.exceptions import ForbiddenError

            raise ForbiddenError("You do not have permission to perform this action")
        return user

    return _check


# ---------------------------------------------------------------------
# Refresh token cookie (new — not present in the original app)
# ---------------------------------------------------------------------
async def get_refresh_token(
    refreshToken: str | None = Cookie(default=None, alias=_settings.REFRESH_COOKIE_NAME),
) -> str:
    if not refreshToken:
        raise UnauthorizedError("Refresh token missing")
    return refreshToken


# ---------------------------------------------------------------------
# Settings (re-exported here for convenient single-import in routers)
# ---------------------------------------------------------------------
async def get_settings_dep() -> Settings:
    return get_settings()
