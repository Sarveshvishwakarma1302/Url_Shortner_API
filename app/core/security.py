"""Password hashing and JWT utilities.

Original MERN equivalents:
    - utils/helper.js: signToken(payload) / verifyToken(token)
        jsonwebtoken.sign(payload, JWT_SECRET, {expiresIn: "1h"})
        jsonwebtoken.verify(token, JWT_SECRET) -> decoded.id
    - user.model.js: bcrypt.hash(password, 10) in a pre("save") hook,
      and the `comparePassword` instance method (bcrypt.compare).

Both hashing and JWT signing use the SAME algorithm family as the
original (bcrypt, HMAC-SHA256/HS256) so there's no cryptographic
behavior change — only where the code lives has changed (moved out of
the ORM model and into an explicit, testable utility module, per the
Repository Pattern / separation-of-concerns instructions).
"""

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

settings = get_settings()

# Original: bcryptjs with the default cost factor (10 rounds) used by
# `bcrypt.hash(password, 10)`.
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=10)


class TokenType(str, Enum):
    """`(str, Enum)` rather than `StrEnum` deliberately — `StrEnum` is
    Python 3.11+ only, and this project targets 3.10+ compatibility
    (matches the pattern already used for `UserRole` in models/user.py).
    """

    ACCESS = "access"
    REFRESH = "refresh"


# ---------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------
def hash_password(plain_password: str) -> str:
    """Original: `bcrypt.hash(this.password, 10)` in the Mongoose pre-save hook."""
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Original: `user.comparePassword(password)` -> `bcrypt.compare(...)`."""
    return _pwd_context.verify(plain_password, hashed_password)


# ---------------------------------------------------------------------
# JWT — access tokens
# ---------------------------------------------------------------------
def create_access_token(user_id: uuid.UUID) -> str:
    """Original: `signToken({id: user._id})` with a 1-hour expiry.

    Payload uses the standard `sub` claim (subject) instead of a bare
    `id` key — a minor, standard-JWT-practice naming change; the token
    still round-trips through `decode_access_token` transparently and
    the cookie-based transport (see core/dependencies.py, Step 10) means
    the frontend never sees or parses the token's internal shape.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": TokenType.ACCESS.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> uuid.UUID:
    """Original: `verifyToken(token)` -> returns `decoded.id`.

    Raises UnauthorizedError (mapped to the original's 401 responses)
    on any invalid/expired/malformed token, rather than letting a raw
    jwt.PyJWTError leak out of the service layer.
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired token") from exc

    if payload.get("type") != TokenType.ACCESS.value:
        raise UnauthorizedError("Invalid token type")

    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token payload") from exc


# ---------------------------------------------------------------------
# JWT — refresh tokens (new capability, not present in the original app)
# ---------------------------------------------------------------------
def create_refresh_token(user_id: uuid.UUID) -> str:
    """New: signed with a SEPARATE secret from access tokens (defense in
    depth) and a much longer expiry, per confirmed scope.
    """
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": TokenType.REFRESH.value,
        "iat": now,
        "exp": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, settings.REFRESH_TOKEN_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_refresh_token(token: str) -> uuid.UUID:
    """New: counterpart to create_refresh_token."""
    try:
        payload = jwt.decode(
            token, settings.REFRESH_TOKEN_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired refresh token") from exc

    if payload.get("type") != TokenType.REFRESH.value:
        raise UnauthorizedError("Invalid token type")

    try:
        return uuid.UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid token payload") from exc


# ---------------------------------------------------------------------
# Password reset tokens (new capability, not present in the original app)
# ---------------------------------------------------------------------
def generate_reset_token() -> str:
    """Opaque, cryptographically random token — deliberately NOT a JWT,
    so it can be stored, single-use-invalidated, and expired independently
    of the JWT signing secret. 32 bytes -> 43-char urlsafe string.
    """
    return secrets.token_urlsafe(32)
