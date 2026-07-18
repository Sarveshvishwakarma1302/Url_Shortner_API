"""Authentication flow schemas.

Original MERN equivalents (exact response shapes preserved):
    - register_user  -> {"message": "register success"}
    - login_user      -> {"user": <user>, "message": "login success"}
    - logout_user     -> {"message": "logout success"}
    - get_current_user -> {"user": <user>}

New, additive (per confirmed scope):
    - refresh access token
    - forgot password  -> returns the reset token directly (no email service)
    - reset password
"""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import UserRead


class RegisterResponse(BaseModel):
    """Matches original exactly: `{"message": "register success"}`."""

    message: str = "register success"


class LoginRequestBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    """Matches original exactly: `{"user": ..., "message": "login success"}`."""

    user: UserRead
    message: str = "login success"


class LogoutResponse(BaseModel):
    """Matches original exactly: `{"message": "logout success"}`."""

    message: str = "logout success"


class CurrentUserResponse(BaseModel):
    """Matches original exactly: `{"user": ...}`."""

    user: UserRead


# ---------------------------------------------------------------------
# New: refresh token flow (not present in original app)
# ---------------------------------------------------------------------
class RefreshResponse(BaseModel):
    message: str = "token refreshed"


# ---------------------------------------------------------------------
# New: forgot / reset password (not present in original app).
# Per confirmed scope: no SMTP integration — the reset token is returned
# directly in the response body rather than emailed.
# ---------------------------------------------------------------------
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str = "password reset token generated"
    # Dev/testing convenience per confirmed scope. In a real deployment
    # with an email provider, this field would be removed and the token
    # would only ever be sent via email.
    reset_token: str
    expires_in_minutes: int


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        if not any(c.isdigit() for c in value):
            raise ValueError("Password must contain at least one digit")
        if not any(c.isalpha() for c in value):
            raise ValueError("Password must contain at least one letter")
        return value


class ResetPasswordResponse(BaseModel):
    message: str = "password reset successful"
