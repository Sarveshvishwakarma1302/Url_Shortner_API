"""Short URL business logic.

Original MERN equivalent:
    - BACKEND/src/services/short_url.service.js
        createShortUrlWithoutUser(url)          -> create_anonymous
        createShortUrlWithUser(url, userId, slug) -> create_for_user
    - Redirect-increment logic lived inline in the controller
      (BACKEND/src/controller/short_url.controller.js ->
      redirectFromShortUrl), calling dao's `getShortUrl`; consolidated
      here into `resolve_and_record_click` so the router stays thin.

Bug fixed (flagging per instructions, not silent): the original
`createShortUrlWithUser` called `getCustomShortUrl(slug)` even when
`slug` was `None` (i.e. when a random code was being generated), which
is a no-op existence check — it never actually verified the *generated*
nanoid was unique before insert; correctness only came from the DB's
unique constraint catching a collision at insert time. Here,
`_generate_unique_code` explicitly checks for collisions with a bounded
retry loop AND the DB unique constraint remains the final safety net
(via `ConflictError` on `IntegrityError`) — belt and suspenders, not a
behavior regression.
"""

import uuid
from datetime import datetime

from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError
from app.models.short_url import ShortUrl
from app.repositories.click_event_repository import ClickEventRepository
from app.repositories.short_url_repository import ShortUrlRepository
from app.utils.short_code import generate_short_code

settings = get_settings()


class ShortUrlService:
    def __init__(
        self,
        short_url_repository: ShortUrlRepository,
        click_event_repository: ClickEventRepository,
    ) -> None:
        self.short_url_repository = short_url_repository
        self.click_event_repository = click_event_repository

    async def _generate_unique_code(self) -> str:
        """Original: `generateNanoId(7)` -> `nanoid(7)`, no pre-check.

        Adds a bounded pre-check retry loop (new, minor hardening) before
        falling back to the DB unique constraint as the ultimate source
        of truth — see module docstring.
        """
        for _ in range(settings.SHORT_CODE_MAX_GENERATION_ATTEMPTS):
            code = generate_short_code(settings.SHORT_CODE_LENGTH)
            existing = await self.short_url_repository.get_by_short_code(code)
            if not existing:
                return code
        # Extremely unlikely with a 7-char nanoid space, but fail loudly
        # rather than silently returning a colliding code.
        raise ConflictError("Could not generate a unique short URL, please try again")

    async def create_anonymous(self, url: str) -> str:
        """Original: `createShortUrlWithoutUser`."""
        code = await self._generate_unique_code()
        try:
            short_url = await self.short_url_repository.create(full_url=url, short_code=code)
        except IntegrityError as exc:
            # Original: caught Mongo error code 11000 -> ConflictError.
            # Same behavior here for the DB-level unique constraint.
            raise ConflictError("Short URL already exists") from exc
        return short_url.short_code

    async def create_for_user(
        self,
        url: str,
        user_id: uuid.UUID,
        slug: str | None = None,
        expires_at: datetime | None = None,
    ) -> str:
        """Original: `createShortUrlWithUser`.

        If `slug` is given: original checked `getCustomShortUrl(slug)`
        and raised "This custom url already exists" on conflict —
        preserved exactly. If not given: generates a unique code (see
        `_generate_unique_code` docstring for the bug fix).
        """
        if slug:
            existing = await self.short_url_repository.get_by_short_code(slug)
            if existing:
                # Original: `throw new Error("This custom url already exists")`
                # Upgraded from a generic 500 Error to the proper 409
                # ConflictError — same class of bug fix as the redirect
                # 404 fix below, flagged per instructions.
                raise ConflictError("This custom url already exists")
            code = slug
        else:
            code = await self._generate_unique_code()

        try:
            short_url = await self.short_url_repository.create(
                full_url=url, short_code=code, user_id=user_id, expires_at=expires_at
            )
        except IntegrityError as exc:
            raise ConflictError("Short URL already exists") from exc
        return short_url.short_code

    async def resolve_and_record_click(
        self,
        short_code: str,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
        referrer: str | None = None,
    ) -> str:
        """Original: `redirectFromShortUrl` controller + `getShortUrl` dao.

        Bug fixed (flagging): original threw a generic
        `new Error("Short URL not found")`, which the global error
        handler would serialize as a 500 Internal Server Error (since it
        wasn't an `AppError` instance) — a "not found" being reported as
        a server error is a genuine bug. This now correctly raises
        `NotFoundError` -> HTTP 404.

        New behavior (optional feature, additive): if the link has
        `expires_at` in the past or `is_active=False`, it's treated as
        not-found rather than redirecting. This check happens BEFORE
        incrementing clicks, so an expired link's click counter isn't
        incremented on a failed visit attempt (the original had no
        expiration concept at all, so there's no prior behavior to
        regress against here).

        New (usage statistics): in addition to the atomic `clicks`
        counter increment (unchanged from the original's approach), a
        `ClickEvent` row is now recorded with the visit's timestamp and
        best-effort IP/user-agent/referrer. This is what backs the new
        "recent clicks" and "clicks by day" analytics — see
        `get_analytics` below. If event logging itself fails for any
        reason, the redirect still succeeds (a missed analytics row
        should never break a user's actual link-following experience) —
        the failure is logged, not raised.
        """
        existing = await self.short_url_repository.get_by_short_code(short_code)
        if not existing:
            raise NotFoundError("Short URL not found")
        if not existing.is_active or await self.short_url_repository.is_expired(existing):
            raise NotFoundError("Short URL not found")

        updated = await self.short_url_repository.increment_clicks_and_get(short_code)
        if not updated:  # pragma: no cover - defensive, race with a delete
            raise NotFoundError("Short URL not found")

        try:
            await self.click_event_repository.record(
                short_url_id=updated.id,
                ip_address=ip_address,
                user_agent=user_agent,
                referrer=referrer,
            )
        except Exception:  # pragma: no cover - defensive
            import logging

            logging.getLogger("app.errors").exception(
                "Failed to record click event for short_code=%s", short_code
            )

        return updated.full_url

    async def get_user_urls(self, user_id: uuid.UUID) -> list[ShortUrl]:
        """Original: `getAllUserUrls` controller -> `getAllUserUrlsDao`.
        Unpaginated, full list — preserved exactly for the existing
        `/api/user/urls` endpoint's behavior.
        """
        return await self.short_url_repository.get_by_user_id(user_id)

    # -------------------------------------------------------------
    # New: pagination / search / sorting (URL_SHORTENER_FEATURES)
    # -------------------------------------------------------------
    async def list_user_urls_paginated(
        self,
        user_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
        sort_by: str,
        sort_order: str,
        search: str | None,
    ) -> tuple[list[ShortUrl], int]:
        return await self.short_url_repository.list_by_user(
            user_id,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_order=sort_order,
            search=search,
        )

    # -------------------------------------------------------------
    # New: update / delete (no MERN equivalent existed)
    # -------------------------------------------------------------
    async def update_url(
        self,
        short_url_id: uuid.UUID,
        user_id: uuid.UUID,
        *,
        full_url: str | None = None,
        is_active: bool | None = None,
        expires_at: datetime | None = None,
    ) -> ShortUrl:
        existing = await self.short_url_repository.get_by_id(short_url_id)
        if not existing or existing.user_id != user_id:
            raise NotFoundError("Short URL not found")
        return await self.short_url_repository.update(
            existing, full_url=full_url, is_active=is_active, expires_at=expires_at
        )

    async def delete_url(self, short_url_id: uuid.UUID, user_id: uuid.UUID) -> None:
        existing = await self.short_url_repository.get_by_id(short_url_id)
        if not existing or existing.user_id != user_id:
            raise NotFoundError("Short URL not found")
        await self.short_url_repository.delete(existing)

    # -------------------------------------------------------------
    # New: analytics (URL_SHORTENER_FEATURES)
    # -------------------------------------------------------------
    async def get_analytics(self, short_code: str, user_id: uuid.UUID) -> dict:
        """New (expanded): now returns real usage statistics, not just
        the running `clicks` total — a recent-clicks list and a
        clicks-per-day series, both backed by the new `ClickEvent` log
        (see models/click_event.py). The underlying `clicks` counter
        itself is unchanged from the original app's approach.
        """
        existing = await self.short_url_repository.get_by_short_code(short_code)
        if not existing or existing.user_id != user_id:
            raise NotFoundError("Short URL not found")

        recent = await self.click_event_repository.get_recent(existing.id, limit=20)
        by_day = await self.click_event_repository.get_clicks_by_day(existing.id, days=30)

        return {
            "short_url": existing,
            "recent_clicks": recent,
            "clicks_by_day": by_day,
        }

    async def get_public(self, short_code: str) -> ShortUrl:
        """New: public lookup (no ownership check) used by the QR code
        endpoint, which is intentionally accessible without auth since
        the short code itself isn't secret once shared.
        """
        existing = await self.short_url_repository.get_by_short_code(short_code)
        if not existing:
            raise NotFoundError("Short URL not found")
        return existing
