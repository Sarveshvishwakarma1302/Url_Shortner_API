"""Datetime helpers.

No MERN equivalent — new, and exists specifically to work around a
cross-database quirk: PostgreSQL's `TIMESTAMP WITH TIME ZONE` round-trips
timezone-aware Python `datetime` objects correctly, but SQLite has no
native timezone-aware timestamp type — `aiosqlite`/`sqlite3` silently
strips `tzinfo` on the way out, returning a naive `datetime` even though
the column was declared `DateTime(timezone=True)` and the value was
originally stored as UTC-aware.

Comparing that naive datetime directly against `datetime.now(timezone.utc)`
(aware) raises `TypeError: can't compare offset-naive and offset-aware
datetimes` — this bit both the password-reset-token expiry check and the
short-URL expiration check, both fixed by routing through this helper.
"""

from datetime import datetime, timezone


def ensure_aware_utc(value: datetime) -> datetime:
    """Attach a UTC tzinfo to a naive datetime; pass through if already aware.

    Safe to call unconditionally on any datetime pulled from the DB
    before comparing it against `datetime.now(timezone.utc)`. All
    datetimes in this app are written as UTC (via `func.now()`/
    `datetime.now(timezone.utc)`), so assuming UTC for a naive value
    read back from SQLite is correct, not a guess.
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value
