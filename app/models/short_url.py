"""ShortUrl ORM model.

Original MERN equivalent:
    - BACKEND/src/models/short_url.model.js (Mongoose schema)

Field-for-field parity:
    - full_url  -> full_url
    - short_url -> short_code   (renamed for clarity: this column holds
                                  just the code, e.g. "aZ3kLq1"; the full
                                  redirect URL is assembled at the API/
                                  service layer as APP_URL + short_code,
                                  exactly like the original controller did
                                  with `process.env.APP_URL + shortUrl`)
    - clicks    -> clicks
    - user      -> user_id (nullable FK — anonymous links remain supported)

New, additive, optional (per URL_SHORTENER_FEATURES "(optional)" items):
    - expires_at   -> URL Expiration
    - is_active    -> lets an expired/disabled link stop redirecting
                       without deleting click history
    - created_at / updated_at -> original schema had no timestamps
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ShortUrl(Base):
    """A shortened URL, optionally owned by a User (anonymous if not)."""

    __tablename__ = "short_urls"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    full_url: Mapped[str] = mapped_column(String(2048), nullable=False)

    # Original: `short_url`, required, unique, indexed. Renamed to
    # `short_code` for clarity (see module docstring) — the wire format
    # (JSON key `shortUrl` in API responses) is preserved at the schema
    # layer so the frontend needs no changes.
    short_code: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )

    clicks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Original: `user` ObjectId ref, optional -> anonymous links allowed.
    # ondelete="CASCADE" here + relationship cascade on the User side
    # means deleting a user deletes their short URLs (new behavior vs.
    # original, explicitly requested by your DATABASE/"Cascade Delete"
    # instruction — flagged since the original Node app never cascaded).
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # --- New, optional features ----------------------------------------
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    owner: Mapped["User | None"] = relationship(back_populates="short_urls")

    # New: per-visit click log backing real usage statistics (see
    # models/click_event.py docstring). Cascade-deletes with the URL.
    click_events: Mapped[list["ClickEvent"]] = relationship(
        back_populates="short_url",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid only
        return f"<ShortUrl id={self.id} short_code={self.short_code!r} clicks={self.clicks}>"
