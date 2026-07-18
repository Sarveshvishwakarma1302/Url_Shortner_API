"""Global exception handlers.

Original MERN equivalent:
    - BACKEND/src/utils/errorHandler.js (`errorHandler`, applied as the
      LAST `app.use(...)` in app.js — Express's convention for a global
      error handler)

FastAPI's idiomatic equivalent isn't a `BaseHTTPMiddleware` (which sits
awkwardly with exceptions raised deep in dependency injection) — it's
`app.add_exception_handler(...)`, registered in main.py (Step 14). These
handler functions reproduce the exact original JSON response shape:
    {"success": false, "message": "..."}

Bug fixed (flagging): the original's fallback branch did
`res.status(500).json({success:false, message: err.message || "Internal Server Error"})`
for ANY non-AppError exception — meaning a raw, unexpected Python/Node
exception's internal message (potentially containing stack details,
SQL fragments, file paths) would be sent straight to the client. The
`unhandled_exception_handler` below logs the real exception server-side
but always returns a generic "Internal Server Error" message to the
client, which is the correct security practice.
"""

import logging

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.core.exceptions import AppError

logger = logging.getLogger("app.errors")


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Original: `if (err instanceof AppError) { res.status(err.statusCode)... }`"""
    if not exc.is_operational:
        logger.error("Non-operational AppError: %s", exc.message, exc_info=exc)
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "message": exc.message},
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """New: FastAPI/Pydantic request validation errors (422) have no
    direct MERN equivalent — the original app did no request validation
    at all beyond Mongoose's `required: true`, which surfaced as a
    generic 500. This gives clients an actual, structured 400 instead.

    Bug fixed (flagging, found via live testing — not caught by the
    earlier syntax-only checks): for custom `@field_validator` failures
    (e.g. the password-strength and URL-format checks), Pydantic v2
    includes the ORIGINAL raised exception object itself under
    `errors()[i]['ctx']['error']` — not a string, the actual `ValueError`
    instance. Passing that straight into `JSONResponse` makes
    `json.dumps` raise `TypeError: Object of type ValueError is not
    JSON serializable`, turning what should be a clean 400 into an
    unhandled 500. `jsonable_encoder` recursively converts any
    non-JSON-native object (including bare exceptions) into a safe
    representation before serialization.
    """
    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "message": "Validation error",
            "errors": jsonable_encoder(exc.errors()),
        },
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Original fallback branch: `res.status(500).json({success:false, message: err.message || "Internal Server Error"})`.

    Fixed (flagging): no longer echoes the raw exception message to the
    client — logs it server-side instead and returns a generic message,
    closing the information-disclosure gap described in the module
    docstring.
    """
    logger.error("Unhandled exception on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"success": False, "message": "Internal Server Error"},
    )
