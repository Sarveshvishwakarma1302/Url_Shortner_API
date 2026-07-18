"""ClickEvent repository.

No MERN equivalent — new capability. See models/click_event.py for why
this exists alongside (not instead of) the original `clicks` counter.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import func, select

from app.models.click_event import ClickEvent
from app.repositories.base_repository import BaseRepository


class ClickEventRepository(BaseRepository[ClickEvent]):
    def __init__(self, session) -> None:
        super().__init__(session, ClickEvent)

    async def record(
        self,
        *,
        short_url_id: uuid.UUID,
        ip_address: str | None,
        user_agent: str | None,
        referrer: str | None,
    ) -> ClickEvent:
        event = ClickEvent(
            short_url_id=short_url_id,
            ip_address=ip_address,
            user_agent=user_agent,
            referrer=referrer,
        )
        return await self.add(event)

    async def get_recent(self, short_url_id: uuid.UUID, limit: int = 20) -> list[ClickEvent]:
        stmt = (
            select(ClickEvent)
            .where(ClickEvent.short_url_id == short_url_id)
            .order_by(ClickEvent.clicked_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_clicks_by_day(
        self, short_url_id: uuid.UUID, days: int = 30
    ) -> list[tuple[date, int]]:
        """Clicks-per-day for the last `days` days, oldest first.

        Uses `func.date(...)` for cross-dialect (SQLite/PostgreSQL) date
        truncation of the timestamp column — both dialects support this
        SQLAlchemy function generically.
        """
        day_col = func.date(ClickEvent.clicked_at)
        stmt = (
            select(day_col.label("day"), func.count().label("count"))
            .where(ClickEvent.short_url_id == short_url_id)
            .group_by(day_col)
            .order_by(day_col.asc())
        )
        result = await self.session.execute(stmt)
        rows = result.all()
        parsed: list[tuple[date, int]] = []
        for day_value, count in rows:
            if isinstance(day_value, str):
                day_value = datetime.strptime(day_value, "%Y-%m-%d").date()
            parsed.append((day_value, count))
        return parsed
