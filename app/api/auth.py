"""Auth endpoints.

Original MERN equivalents:
    - BACKEND/src/routes/auth.routes.js
    - BACKEND/src/controller/auth.controller.js

    POST /api/auth/register -> register            (unchanged path/method)
    POST /api/auth/login    -> login                (unchanged path/method)
    POST /api/auth/logout   -> logout                (unchanged — see confirmed
                                                        scope note on the
                                                        frontend's GET/POST
                                                        mismatch, flagged below)
    GET  /api/auth/me       -> get_me                (unchanged path/method)

New, additive (confirmed scope): POST /refresh, POST /forgot-password,
POST /reset-password.

Controllers here are intentionally thin — they call into `AuthService`
and translate the result into an HTTP response (status code + cookies),
per your "Controllers should remain thin" instruction. All business
logic (conflict checks, password verification, token creation) lives in
`app/services/auth_service.py`.
"""

from fastapi import APIRouter, Depends, Response

from app.core.config import Settings, get_settings
from app.core.dependencies import get_auth_service, get_current_user, get_refresh_token
from app.models.user import User
from app.schemas.auth import (
    CurrentUserResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequestBody,
    LoginResponse,
    LogoutResponse,
    RefreshResponse,
    RegisterResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
)
from app.schemas.user import UserRegisterRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str, settings: Settings) -> None:
    """Original: `res.cookie("accessToken", token, cookieOptions)` — a
    single cookie. The refresh token cookie is new (confirmed scope).
    """
    response.set_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=settings.COOKIE_HTTPONLY,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_COOKIE_MAX_AGE_SECONDS,
        path="/",
    )
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=settings.COOKIE_HTTPONLY,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_COOKIE_MAX_AGE_SECONDS,
        path="/",
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Original: `res.clearCookie("accessToken", cookieOptions)`."""
    response.delete_cookie(key=settings.ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(key=settings.REFRESH_COOKIE_NAME, path="/")


@router.post("/register", response_model=RegisterResponse)
async def register(
    body: UserRegisterRequest,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> RegisterResponse:
    """Original: `register_user`. Response body is identical
    (`{"message": "register success"}`); the user object is NOT
    returned here, matching the original exactly (only `login` returns
    the user).
    """
    access_token, refresh_token, _user = await auth_service.register(
        body.name, body.email, body.password
    )
    _set_auth_cookies(response, access_token, refresh_token, settings)
    return RegisterResponse()


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequestBody,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    """Original: `login_user`."""
    access_token, refresh_token, user = await auth_service.login(body.email, body.password)
    _set_auth_cookies(response, access_token, refresh_token, settings)
    return LoginResponse(user=user)


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    """Original: `logout_user`, mounted as POST in the Express router.

    Confirmed scope note: the React frontend's `logoutUser()` currently
    calls `GET /api/auth/logout` (a pre-existing bug in the shipped
    frontend — see migration report). This endpoint is implemented as
    POST to match the original backend router; the frontend call site
    will need a one-line fix (`.get` -> `.post`) to actually work, which
    is intentionally NOT made here since it's outside the backend
    migration scope.
    """
    _clear_auth_cookies(response, settings)
    return LogoutResponse()


@router.get("/me", response_model=CurrentUserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> CurrentUserResponse:
    """Original: `get_current_user`, guarded by `authMiddleware`."""
    return CurrentUserResponse(user=current_user)


# -----------------------------------------------------------------
# New: refresh token flow (confirmed scope)
# -----------------------------------------------------------------
@router.post("/refresh", response_model=RefreshResponse)
async def refresh_token_endpoint(
    response: Response,
    refresh_token: str = Depends(get_refresh_token),
    auth_service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> RefreshResponse:
    new_access_token = await auth_service.refresh(refresh_token)
    response.set_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        value=new_access_token,
        httponly=settings.COOKIE_HTTPONLY,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_COOKIE_MAX_AGE_SECONDS,
        path="/",
    )
    return RefreshResponse()


# -----------------------------------------------------------------
# New: forgot / reset password (confirmed scope — token returned
# directly in the response body, no email service configured)
# -----------------------------------------------------------------
@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    body: ForgotPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> ForgotPasswordResponse:
    token, expires_in_minutes = await auth_service.forgot_password(body.email)
    return ForgotPasswordResponse(reset_token=token, expires_in_minutes=expires_in_minutes)


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(
    body: ResetPasswordRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> ResetPasswordResponse:
    await auth_service.reset_password(body.token, body.new_password)
    return ResetPasswordResponse()
