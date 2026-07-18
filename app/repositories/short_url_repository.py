"""ShortUrl repository.

Original MERN equivalents:
    - BACKEND/src/dao/short_url.js
        saveShortUrl(shortUrl, longUrl, userId) -> create
        getShortUrl(shortUrl)                    -> increment_clicks_and_get
            (original used Mongoose's `findOneAndUpdate` with `$inc` for
            an atomic read+increment; reproduced here with SQL
            `UPDATE ... RETURNING`, which is equally atomic at the
            database level)
        getCustomShortUrl(slug)                  -> get_by_short_code
    - BACKEND/src/dao/user.dao.js
        getAllUserUrlsDao(id)                    -> get_by_user_id
            (moved here — see user_repository.py docstring for why)

New, additive methods (no MERN equivalent) support the Pagination /
Filtering / Sorting / Search / Analytics requirements from
URL_SHORTENER_FEATURES: `list_by_user` (paginated+searchable+sortable),
`update`, `count_by_user`.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, func, or_, select, update

from app.models.short_url import ShortUrl
from app.repositories.base_repository import BaseRepository
from app.utils.datetime_utils import ensure_aware_utc


class ShortUrlRepository(BaseRepository[ShortUrl]):
    def __init__(self, session) -> None:
        super().__init__(session, ShortUrl)

    async def get_by_short_code(self, short_code: str) -> ShortUrl | None:
        """Original: `getCustomShortUrl(slug)` — a plain lookup, no
        increment. Used for pre-checking custom-slug collisions and for
        the analytics-by-code endpoint.
        """
        result = await self.session.execute(
            select(ShortUrl).where(ShortUrl.short_code == short_code)
        )
        return result.scalar_one_or_none()

    async def increment_clicks_and_get(self, short_code: str) -> ShortUrl | None:
        """Atomically increment `clicks` and return the updated row.

        Original: `urlSchema.findOneAndUpdate({short_url}, {$inc:{clicks:1}})`
        — a single atomic read+increment at the DB level. Reproduced here
        with `UPDATE ... RETURNING`, which is likewise a single atomic
        statement (no separate SELECT then UPDATE race window).
        """
        stmt = (
            update(ShortUrl)
            .where(ShortUrl.short_code == short_code)
            .values(clicks=ShortUrl.clicks + 1)
            .returning(ShortUrl)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        full_url: str,
        short_code: str,
        user_id: uuid.UUID | None = None,
        expires_at: datetime | None = None,
    ) -> ShortUrl:
        short_url = ShortUrl(
            full_url=full_url,
            short_code=short_code,
            user_id=user_id,
            expires_at=expires_at,
        )
        return await self.add(short_url)

    async def get_by_user_id(self, user_id: uuid.UUID) -> list[ShortUrl]:
        """Original: `getAllUserUrlsDao` — every row, unpaginated,
        unsorted. Preserved as-is for exact behavioral parity; use
        `list_by_user` below for the new paginated/searchable variant.
        """
        result = await self.session.execute(
            select(ShortUrl).where(ShortUrl.user_id == user_id)
        )
        return list(result.scalars().all())

    async def list_by_user(
        self,
        user_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
        sort_by: str,
        sort_order: str,
        search: str | None,
    ) -> tuple[list[ShortUrl], int]:
        """New: paginated, searchable, sortable listing.

        Returns (items, total_count) so the service layer can build a
        `PaginatedResponse` without a second round-trip.
        """
        conditions = [ShortUrl.user_id == user_id]
        if search:
            like = f"%{search}%"
            conditions.append(
                or_(ShortUrl.full_url.ilike(like), ShortUrl.short_code.ilike(like))
            )

        sort_column = getattr(ShortUrl, sort_by, ShortUrl.created_at)
        order_expr = sort_column.desc() if sort_order == "desc" else sort_column.asc()

        count_stmt = select(func.count()).select_from(ShortUrl).where(and_(*conditions))
        total = (await self.session.execute(count_stmt)).scalar_one()

        list_stmt = (
            select(ShortUrl)
            .where(and_(*conditions))
            .order_by(order_expr)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.session.execute(list_stmt)).scalars().all())
        return items, total

    async def update(self, short_url: ShortUrl, **fields) -> ShortUrl:
        """New: original app had no update endpoint at all."""
        for key, value in fields.items():
            if value is not None:
                setattr(short_url, key, value)
        await self.session.flush()
        await self.session.refresh(short_url)
        return short_url

    async def is_expired(self, short_url: ShortUrl) -> bool:
        """New: helper for the optional URL-expiration feature.

        `ensure_aware_utc` is required here for the same reason it's
        used in auth_service.reset_password: SQLite silently strips
        `tzinfo` from timestamps on read, so `short_url.expires_at`
        comes back naive even though it was written as UTC-aware —
        comparing it directly against `datetime.now(timezone.utc)`
        raises `TypeError: can't compare offset-naive and offset-aware
        datetimes` (PostgreSQL doesn't have this problem, which is why
        this only surfaced during live testing, not the earlier
        syntax-only checks).
        """
        if short_url.expires_at is None:
            return False
        return ensure_aware_utc(short_url.expires_at) <= datetime.now(timezone.utc)
