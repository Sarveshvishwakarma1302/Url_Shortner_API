"""FastAPI application entry point.

Original MERN equivalent:
    - BACKEND/app.js

Wires together everything built in Steps 3-13:
    - Settings + logging configuration
    - Database lifespan (dev-only auto-create; production uses Alembic)
    - CORS, request logging, and (optional) rate-limiting middleware
    - Global exception handlers (AppError, validation, unhandled)
    - Routers, in the order that matters (redirect_router LAST — see
      app/api/short_urls.py's module docstring for why)

Run with:
    uvicorn app.main:app --host 0.0.0.0 --port 3000 --reload   (dev)
    uvicorn app.main:app --host 0.0.0.0 --port 3000 --workers 4 (prod, behind a process manager)
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.api.auth import router as auth_router
from app.api.short_urls import api_router as short_url_api_router
from app.api.short_urls import redirect_router
from app.api.users import router as user_router
from app.core.config import get_settings
from app.core.database import init_db
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.middleware.cors import add_cors_middleware
from app.middleware.error_middleware import (
    app_error_handler,
    unhandled_exception_handler,
    validation_error_handler,
)
from app.middleware.logging_middleware import RequestLoggingMiddleware
from app.middleware.rate_limit import add_rate_limiting

settings = get_settings()
configure_logging(settings)
logger = logging.getLogger("app.startup")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hook. Original had no equivalent lifecycle hook
    beyond `mongoose.connect(...)` called at module load time in
    `monogo.config.js`.

    `init_db()` (create_all) runs ONLY in development, as a convenience
    so a fresh clone works with zero setup. Staging/production schemas
    are expected to be managed exclusively through Alembic migrations
    (Step 15) — running create_all against a production database that's
    also managed by Alembic can desync the two, so it's deliberately
    gated off outside of `development`.
    """
    if settings.ENVIRONMENT == "development":
        await init_db()
        logger.info("Development mode: ensured tables via init_db().")
    else:
        logger.info("Non-development environment: skipping init_db(); use Alembic migrations.")
    logger.info("%s starting up (environment=%s)", settings.APP_NAME, settings.ENVIRONMENT)
    yield
    logger.info("%s shutting down.", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    description="Production-ready FastAPI URL Shortener (migrated from a MERN stack app).",
    version="1.0.0",
    lifespan=lifespan,
    # Swagger + Redoc enabled per instructions (these are FastAPI's
    # defaults, kept explicit here for clarity).
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ---------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------
# Original: app.use(cors({origin: 'http://localhost:5173', credentials: true}))
add_cors_middleware(app, settings)

# New: request logging (original had none).
app.add_middleware(RequestLoggingMiddleware)

# New, optional: rate limiting (original had none). No-op if
# RATE_LIMIT_ENABLED=false.
add_rate_limiting(app, settings)

# ---------------------------------------------------------------------
# Exception handlers (replaces errorHandler.js's app.use(errorHandler))
# ---------------------------------------------------------------------
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# ---------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------
# Original Express mount order (app.js):
#   app.use("/api/auth", authRouter)
#   app.use("/api", shortUrlRouter)      // includes POST /create
#   app.use("/api/user", userRouter)
#   app.get("/:id", redirectFromShortUrl) // registered LAST, root-level
#
# Same effective order preserved here. `redirect_router` MUST stay last:
# `/{short_code}` is a catch-all single-segment path that would otherwise
# shadow more specific routes (e.g. it would swallow "/docs" as a
# "short_code" of literal value "docs" if mounted earlier).
app.include_router(auth_router)
app.include_router(short_url_api_router)
app.include_router(user_router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """New: no MERN equivalent — a basic liveness endpoint, standard
    practice for production deployments (load balancer health checks).

    Registered BEFORE `redirect_router` deliberately: `/{short_code}` is
    a catch-all single-segment path, and FastAPI/Starlette matches
    routes in registration order. If this were registered after
    `redirect_router`, a request to `/health` would instead be swallowed
    by the redirect route (treating "health" as a short code) and never
    reach this handler.
    """
    return {"status": "ok"}


# Registered LAST for the reason explained above and in
# app/api/short_urls.py's module docstring.
app.include_router(redirect_router)
