"""ClickEvent ORM model.

No MERN equivalent — the original app only ever stored a single running
`clicks: Number` counter on the ShortUrl document itself, with no
per-visit record. This is genuinely new: a lightweight event log that
enables real usage statistics (clicks-over-time, a recent-clicks list)
on top of the existing counter, without changing how the counter itself
works (`ShortUrl.clicks` is still incremented atomically on every
redirect — see repositories/short_url_repository.py).

Deliberately minimal columns: just enough for "when" and "roughly who/
where from" without turning this into a full analytics/tracking system
(no fingerprinting, no persistent visitor IDs). IP address and user
agent are stored as free-text/best-effort, since the redirect endpoint
is unauthenticated by design (anyone can visit a short link).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ClickEvent(Base):
    """A single recorded visit to a short URL."""

    __tablename__ = "click_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    short_url_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("short_urls.id", ondelete="CASCADE"), nullable=False, index=True
    )

    clicked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # Best-effort, nullable — the redirect endpoint has no auth, and
    # clients aren't required to send a User-Agent or forwarded IP.
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    referrer: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    short_url: Mapped["ShortUrl"] = relationship(back_populates="click_events")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid only
        return f"<ClickEvent id={self.id} short_url_id={self.short_url_id} clicked_at={self.clicked_at}>"
