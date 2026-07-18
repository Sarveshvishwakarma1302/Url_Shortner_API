"""Shared/generic schemas used across multiple routers.

Nothing here has a direct MERN equivalent — the original app never
implemented pagination or a generic response envelope. These are new,
additive building blocks for the "Pagination / Filtering / Sorting /
Search" requirements from URL_SHORTENER_FEATURES, kept separate from the
per-domain schemas so they stay reusable.
"""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class MessageResponse(BaseModel):
    """Generic `{ "message": "..." }` envelope.

    Matches the original app's habit of returning a bare message on
    simple mutations (register/logout/etc.), e.g. `{message:"logout success"}`.
    """

    message: str


class PaginationParams(BaseModel):
    """Query-parameter model for list endpoints.

    New capability (original `/api/user/urls` returned every row,
    unpaginated). Defaults preserve today's "return everything" behavior
    when a client omits these params, so nothing breaks by adding this.
    """

    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, description="1-indexed page number")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")
    sort_by: str = Field(default="created_at", description="Field to sort by")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$")
    search: str | None = Field(
        default=None, description="Free-text search over full_url / short_code"
    )


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated list envelope: items + pagination metadata."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
