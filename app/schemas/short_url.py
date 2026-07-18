"""ShortUrl-related Pydantic schemas.

Original MERN equivalents (exact response shapes preserved):
    - POST /api/create        -> {"shortUrl": "<APP_URL><code>"}
    - POST /api/user/urls     -> {"message": "success", "urls": [<url>, ...]}

The React frontend's `UserUrl.jsx` component reads `url._id`, `url.full_url`,
`url.short_url`, and `url.clicks` directly off each item in that `urls`
array (confirmed by reading the component source) — `ShortUrlItem` below
reproduces that exact shape via field aliases, even though the DB column
backing "short_url" is internally named `short_code` (see models/short_url.py).

New, additive fields (`expires_at`, `is_active`) are included in the read
schema but the frontend simply won't reference them — additive fields
never break existing consumers.
"""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.validators import is_url_safe_slug, is_valid_http_url


class ShortUrlCreateRequest(BaseModel):
    """Body for POST /api/create. Field names (`url`, `slug`) match the
    original exactly.
    """

    url: str = Field(min_length=1, max_length=2048, description="The long URL to shorten")
    slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=64,
        description="Optional custom short code (authenticated users only, matching original behavior)",
    )

    @field_validator("url")
    @classmethod
    def url_must_look_like_a_url(cls, value: str) -> str:
        """Original app did ZERO URL format validation — any string was
        accepted and stored as-is. This adds a minimal sanity check
        (must start with http:// or https://) as a hardening measure.
        Flagging since it's stricter than original: a bare "example.com"
        that the old backend would have silently accepted is now rejected.
        """
        if not is_valid_http_url(value):
            raise ValueError("url must start with http:// or https://")
        return value

    @field_validator("slug")
    @classmethod
    def slug_must_be_url_safe(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not is_url_safe_slug(value):
            raise ValueError("slug may only contain letters, digits, '-' and '_'")
        return value


class ShortUrlCreateResponse(BaseModel):
    """Matches original exactly: `{"shortUrl": "<APP_URL><code>"}`."""

    shortUrl: str


class ShortUrlItem(BaseModel):
    """A single short URL as returned in list endpoints.

    `id` uses `alias="_id"` (governs BOTH input and output — we want
    `_id` on the wire either way, matching the original Mongoose shape).

    `short_url` uses `validation_alias="short_code"` (input-only) —
    NOT `alias`. This distinction matters and was originally gotten
    wrong: setting a plain `alias="short_code"` makes Pydantic use that
    alias for BOTH reading the ORM attribute (`short_code`, correct)
    AND serializing the response (also `short_code` — WRONG, since the
    frontend expects the JSON key `short_url`). `validation_alias`
    scopes the alias to input only, so the ORM's `short_code` attribute
    still populates this field, but serialization falls back to the
    field's own name (`short_url`) on the wire, matching the frontend.
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID = Field(alias="_id")
    full_url: str
    short_url: str = Field(validation_alias="short_code")
    clicks: int
    created_at: datetime
    # New, additive — safe for the existing frontend to ignore.
    expires_at: datetime | None = None
    is_active: bool = True


class UserUrlsResponse(BaseModel):
    """Matches original exactly: `{"message": "success", "urls": [...]}`."""

    message: str = "success"
    urls: list[ShortUrlItem]


class ShortUrlUpdateRequest(BaseModel):
    """New: original app had no update endpoint at all."""

    full_url: str | None = Field(default=None, min_length=1, max_length=2048)
    is_active: bool | None = None
    expires_at: datetime | None = None

    @field_validator("full_url")
    @classmethod
    def url_must_look_like_a_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not is_valid_http_url(value):
            raise ValueError("full_url must start with http:// or https://")
        return value


class ClickEventItem(BaseModel):
    """A single recorded visit. New — see models/click_event.py."""

    model_config = ConfigDict(from_attributes=True)

    clicked_at: datetime
    ip_address: str | None = None
    user_agent: str | None = None
    referrer: str | None = None


class ClicksByDay(BaseModel):
    """One day's click count. New — powers a simple trend chart client-side."""

    day: date
    count: int


class ShortUrlAnalytics(BaseModel):
    """New: original app tracked only a raw `clicks` counter with no
    breakdown. `total_clicks`/`created_at`/`last_updated_at` are built on
    that same counter (no behavior change there); `recent_clicks` and
    `clicks_by_day` are genuinely new, backed by the new `ClickEvent`
    log — real usage statistics, not just a running total.
    """

    short_url: str = Field(validation_alias="short_code")
    total_clicks: int
    created_at: datetime
    last_updated_at: datetime
    recent_clicks: list[ClickEventItem] = Field(default_factory=list)
    clicks_by_day: list[ClicksByDay] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
