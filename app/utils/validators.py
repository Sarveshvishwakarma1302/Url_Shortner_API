"""Shared validation helpers.

No MERN equivalent — the original app did zero input validation beyond
Mongoose's `required: true`. These are new, and are factored out here
specifically to avoid duplicating the same check across multiple
Pydantic schemas (`ShortUrlCreateRequest.url` and
`ShortUrlUpdateRequest.full_url` both need the identical rule), per the
DRY instruction.
"""


def is_valid_http_url(value: str) -> bool:
    """Minimal sanity check: must start with http:// or https://.

    Deliberately not using a full RFC 3986 parser / `pydantic.HttpUrl`
    here: the original app accepted arbitrary strings as `full_url`, and
    a fully strict validator could reject edge cases (e.g. URLs with
    unusual but valid characters) that the original backend happily
    stored. This keeps the hardening minimal and predictable rather than
    silently narrowing what counts as a "valid" URL beyond what's needed
    to catch obvious garbage input.
    """
    return value.startswith("http://") or value.startswith("https://")


def is_url_safe_slug(value: str) -> bool:
    """Custom short-code slugs may only contain letters, digits, '-', '_'.

    No original equivalent — the original app never validated `slug` at
    all, relying entirely on the DB unique constraint to reject
    duplicates (but not malformed values, e.g. a slug containing `/`,
    which would have broken the `GET /:id` route matching).
    """
    return all(c.isalnum() or c in "-_" for c in value)
