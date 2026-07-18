"""Optional rate limiting.

No MERN equivalent — the original app had no rate limiting at all. This
fulfills the "(optional)" Rate Limiter item under MIDDLEWARE.

Uses `slowapi` (a Flask-limiter-style library for Starlette/FastAPI),
keyed by client IP, with an in-memory backend by default (swap the
`storage_uri` for Redis in a multi-process production deployment, since
in-memory limits are per-process and won't be shared across workers).

Gated by `settings.RATE_LIMIT_ENABLED` so it can be disabled entirely
(e.g. in tests) without code changes. `default_limits` + `SlowAPIMiddleware`
together apply `RATE_LIMIT_DEFAULT` to every route automatically — without
both of those, slowapi only enforces limits on routes explicitly decorated
with `@limiter.limit(...)`, which would silently do nothing app-wide.
"""

from fastapi import FastAPI
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.core.config import Settings

limiter = Limiter(key_func=get_remote_address)


def add_rate_limiting(app: FastAPI, settings: Settings) -> None:
    if not settings.RATE_LIMIT_ENABLED:
        return
    limiter.default_limits = [settings.RATE_LIMIT_DEFAULT]
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
