"""Request logging middleware.

No MERN equivalent — the original `app.js` had zero request-level
logging (only two stray `console.log` calls buried in
`utils/helper.js`/`utils/attachUser.js`, both incidental debug leftovers,
not real logging). This is a new, additive capability fulfilling the
"Request Logging" item under MIDDLEWARE in the instructions.

Implemented as Starlette `BaseHTTPMiddleware` (FastAPI's supported
middleware mechanism — Express's `app.use(fn)` equivalent).
"""

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("app.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Logs method, path, status code, and duration for every request.

    Also stamps a `X-Request-ID` response header and attaches the same
    id to `request.state.request_id`, so it can be included in
    downstream log lines (e.g. inside services) for correlation.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()

        response = await call_next(request)

        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s -> %s (%.2fms) [%s]",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response
