"""CORS configuration.

Original MERN equivalent (BACKEND/app.js):
    app.use(cors({
        origin: 'http://localhost:5173',
        credentials: true
    }))

Hardcoded origin is replaced with `settings.FRONTEND_ORIGIN` (Step 4),
so it's environment-configurable rather than baked into source — but the
default value and `credentials: true` behavior (required since the app
uses cookie-based auth, not Authorization headers) are preserved exactly.
"""

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.core.config import Settings


def add_cors_middleware(app: FastAPI, settings: Settings) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_ORIGIN],
        allow_credentials=True,  # required: cookie-based auth (accessToken cookie)
        allow_methods=["*"],
        allow_headers=["*"],
    )
