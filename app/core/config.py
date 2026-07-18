"""Application configuration.

Original MERN equivalents being replaced:
    - BACKEND/src/config/config.js        (cookieOptions)
    - BACKEND/src/config/monogo.config.js (Mongo connection string / env)
    - scattered `process.env.X` reads in app.js, helper.js, short_url.controller.js

All environment-driven values are centralized here as a single typed,
validated Pydantic ``Settings`` object, loaded once and imported everywhere
via the ``get_settings()`` dependency (cached with ``lru_cache`` so the
.env file is parsed only once per process).
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings, sourced from environment variables / .env.

    Field names are UPPER_SNAKE in .env by convention; pydantic-settings
    matches them case-insensitively to the attribute names below.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # General / environment
    # ------------------------------------------------------------------
    APP_NAME: str = "URL Shortener API"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True

    # Original app.js hardcodes `app.listen(3000, ...)`.
    HOST: str = "0.0.0.0"
    PORT: int = 3000

    # Original: process.env.APP_URL, prefixed onto generated short codes
    # e.g. res.json({ shortUrl: process.env.APP_URL + shortUrl })
    APP_URL: str = "http://localhost:3000/"

    # Original: CORS origin hardcoded to 'http://localhost:5173' in app.js
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    # Original: process.env.MONGO_URI (MongoDB connection string).
    # Replaced with a SQLAlchemy DATABASE_URL. Defaults to local SQLite
    # for development; set to a postgresql+psycopg:// URL in production.
    DATABASE_URL: str = "sqlite+aiosqlite:///./url_shortener.db"

    # Echo raw SQL to logs — useful in development only.
    DATABASE_ECHO: bool = False

    # ------------------------------------------------------------------
    # Authentication / JWT
    # ------------------------------------------------------------------
    # Original: process.env.JWT_SECRET, signToken(payload, secret, {expiresIn: "1h"})
    JWT_SECRET: str = Field(
        default="CHANGE_ME_INSECURE_DEV_SECRET",
        description="HMAC signing secret for JWTs. MUST be overridden in production.",
    )
    JWT_ALGORITHM: str = "HS256"

    # Access token: parity with original 1-hour expiry (jsonwebtoken expiresIn: "1h")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Refresh token: new capability, not present in original app.
    REFRESH_TOKEN_SECRET: str = Field(
        default="CHANGE_ME_INSECURE_DEV_REFRESH_SECRET",
        description="Separate signing secret for refresh tokens (defense in depth).",
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # Password reset token: new capability. Per confirmed scope, the token
    # is returned directly in the API response body (no SMTP integration).
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30

    # ------------------------------------------------------------------
    # Cookies
    # ------------------------------------------------------------------
    # Original cookieOptions (config.js):
    #   httpOnly: true, secure: NODE_ENV === "production",
    #   sameSite: "Lax", maxAge: 1000 * 60 * 60  (comment said "5 minutes",
    #   value is actually 1 hour — original comment was stale/incorrect;
    #   we keep the real 1-hour behavior and drop the misleading comment).
    ACCESS_COOKIE_NAME: str = "accessToken"
    REFRESH_COOKIE_NAME: str = "refreshToken"
    COOKIE_HTTPONLY: bool = True
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    @computed_field
    @property
    def COOKIE_SECURE(self) -> bool:
        """True only in production — mirrors `secure: NODE_ENV === "production"`."""
        return self.ENVIRONMENT == "production"

    @computed_field
    @property
    def ACCESS_COOKIE_MAX_AGE_SECONDS(self) -> int:
        return self.ACCESS_TOKEN_EXPIRE_MINUTES * 60

    @computed_field
    @property
    def REFRESH_COOKIE_MAX_AGE_SECONDS(self) -> int:
        return self.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60

    # ------------------------------------------------------------------
    # Short URL generation
    # ------------------------------------------------------------------
    # Original: generateNanoId(7) -> nanoid(7)
    SHORT_CODE_LENGTH: int = 7
    SHORT_CODE_MAX_GENERATION_ATTEMPTS: int = 5

    # ------------------------------------------------------------------
    # Rate limiting (optional, per URL_SHORTENER_FEATURES)
    # ------------------------------------------------------------------
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: str = "100/minute"

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = False


@lru_cache
def get_settings() -> Settings:
    """Return a cached ``Settings`` instance.

    Using ``lru_cache`` ensures the .env file is read and validated once,
    and the same object is reused across the app (and easily overridden
    in tests via FastAPI's dependency_overrides).
    """
    return Settings()
