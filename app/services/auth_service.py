"""Authentication business logic.

Original MERN equivalent:
    - BACKEND/src/services/auth.service.js

    registerUser(name, email, password) -> register
    loginUser(email, password)          -> login

Controllers used to call these directly and handle cookies themselves;
in the FastAPI version, the router (Step 12) calls these service methods
and is responsible only for translating the returned data into an HTTP
response (setting cookies, status codes) — the router stays thin, exactly
as your SERVICES instruction requires ("Controllers should remain thin").

New, additive methods (confirmed scope): refresh, forgot_password,
reset_password.
"""

import uuid
from datetime import datetime, timedelta, timezone

from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_reset_token,
    hash_password,
    verify_password,
)
from app.core.config import get_settings
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.utils.datetime_utils import ensure_aware_utc

settings = get_settings()


class AuthService:
    def __init__(self, user_repository: UserRepository) -> None:
        self.user_repository = user_repository

    async def register(self, name: str, email: str, password: str) -> tuple[str, str, User]:
        """Original: `registerUser`.

        Original returned `{token, user}`. This returns
        `(access_token, refresh_token, user)` — the extra refresh token
        is the only addition; the conflict check and user creation
        behavior are otherwise identical.
        """
        existing = await self.user_repository.get_by_email(email)
        if existing:
            # Original: `throw new ConflictError("User already exists")`
            raise ConflictError("User already exists")

        hashed = hash_password(password)
        user = await self.user_repository.create(name=name, email=email, hashed_password=hashed)

        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)
        return access_token, refresh_token, user

    async def login(self, email: str, password: str) -> tuple[str, str, User]:
        """Original: `loginUser`.

        Original: generic "Invalid email or password" for both
        "user not found" and "wrong password" — preserved exactly here
        (deliberately not distinguishing the two, which is the correct
        security practice the original already followed, avoiding
        user-enumeration via error message).
        """
        user = await self.user_repository.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")

        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)
        return access_token, refresh_token, user

    async def get_current_user(self, user_id: uuid.UUID) -> User:
        """Original: `get_current_user` controller just echoed `req.user`,
        which `attachUser`/`authMiddleware` had already loaded. Here the
        loading itself is done by the `get_current_user` dependency
        (Step 10); this method exists for symmetry / explicit use from
        the router where re-fetching is desired.
        """
        user = await self.user_repository.get_by_id(user_id)
        if not user:
            raise UnauthorizedError("Unauthorized")
        return user

    # -------------------------------------------------------------
    # New: refresh token flow
    # -------------------------------------------------------------
    async def refresh(self, refresh_token: str) -> str:
        """New: exchange a valid refresh token for a new access token.

        Note: refresh tokens are stateless JWTs here (not stored in the
        DB), so an individual refresh token cannot be revoked before its
        natural expiry — logout only clears the cookie client-side. This
        is a deliberate scope trade-off (avoids adding a token-storage
        table for a small app); documenting it so it's a visible choice,
        not a silent gap.
        """
        user_id = decode_refresh_token(refresh_token)
        user = await self.user_repository.get_by_id(user_id)
        if not user or not user.is_active:
            raise UnauthorizedError("Unauthorized")
        return create_access_token(user.id)

    # -------------------------------------------------------------
    # New: forgot / reset password flow
    # -------------------------------------------------------------
    async def forgot_password(self, email: str) -> tuple[str, int]:
        """New. Per confirmed scope: no email service — the token is
        generated, stored (hashed lookup key), and returned directly to
        the caller in the API response.

        Returns (reset_token, expires_in_minutes). Deliberately does NOT
        raise if the email doesn't exist — returning a fake-looking
        token for an unknown email would be more "correct" against
        user-enumeration, but since the token is being handed back in
        the response either way (not emailed), a caller providing an
        unknown email will just get an error here. This is a genuine
        limitation of "no email service" mode, called out for visibility.
        """
        user = await self.user_repository.get_by_email(email)
        if not user:
            raise BadRequestError("No account found with that email")

        token = generate_reset_token()
        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES
        )
        user.reset_password_token = token
        user.reset_password_expires_at = expires_at
        await self.user_repository.session.flush()
        return token, settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES

    async def reset_password(self, token: str, new_password: str) -> None:
        """New. Validates the opaque reset token, its expiry, then
        updates the password hash and invalidates the token (single-use).
        """
        user = await self.user_repository.get_by_reset_token(token)
        if not user or not user.reset_password_expires_at:
            raise BadRequestError("Invalid or expired reset token")

        if ensure_aware_utc(user.reset_password_expires_at) <= datetime.now(timezone.utc):
            raise BadRequestError("Invalid or expired reset token")

        user.hashed_password = hash_password(new_password)
        user.reset_password_token = None
        user.reset_password_expires_at = None
        await self.user_repository.session.flush()
