"""User-scoped endpoints (the user's own short URLs).

Original MERN equivalents:
    - BACKEND/src/routes/user.routes.js
    - BACKEND/src/controller/user.controller.js

    POST /api/user/urls -> get_all_user_urls   (unchanged path/method,
                                                  unchanged response shape)

New, additive: GET /api/user/urls/paginated (search/sort/pagination).
"""

from fastapi import APIRouter, Depends

from app.core.dependencies import get_current_user, get_short_url_service
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationParams
from app.schemas.short_url import ShortUrlItem, UserUrlsResponse
from app.services.short_url_service import ShortUrlService

router = APIRouter(prefix="/api/user", tags=["users"])


@router.post("/urls", response_model=UserUrlsResponse)
async def get_all_user_urls(
    current_user: User = Depends(get_current_user),
    short_url_service: ShortUrlService = Depends(get_short_url_service),
) -> UserUrlsResponse:
    """Original: `getAllUserUrls` controller.

    Deliberately kept as POST (matching the original router) even though
    it only reads data — GET would be more RESTful, but changing the
    HTTP method would break the frontend's existing `axiosInstance.post(...)`
    call. Preserved exactly; see the new paginated GET endpoint below for
    a REST-conventional alternative.
    """
    urls = await short_url_service.get_user_urls(current_user.id)
    return UserUrlsResponse(urls=urls)


# -----------------------------------------------------------------
# New: paginated / searchable / sortable listing
# -----------------------------------------------------------------
@router.get("/urls/paginated", response_model=PaginatedResponse[ShortUrlItem])
async def get_user_urls_paginated(
    params: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    short_url_service: ShortUrlService = Depends(get_short_url_service),
) -> PaginatedResponse[ShortUrlItem]:
    items, total = await short_url_service.list_user_urls_paginated(
        current_user.id,
        page=params.page,
        page_size=params.page_size,
        sort_by=params.sort_by,
        sort_order=params.sort_order,
        search=params.search,
    )
    total_pages = (total + params.page_size - 1) // params.page_size if total else 0
    return PaginatedResponse[ShortUrlItem](
        items=[ShortUrlItem.model_validate(item) for item in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
        total_pages=total_pages,
    )
