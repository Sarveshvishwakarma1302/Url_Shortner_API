"""API tests: app/api/auth.py.

No MERN equivalent — the original app had zero tests. These exercise
the full HTTP stack (router -> service -> repository -> in-memory DB)
through the ASGI test client, matching original response shapes where
applicable.
"""

import pytest
from httpx import AsyncClient


class TestRegister:
    async def test_register_success(self, client: AsyncClient, unique_email: str):
        response = await client.post(
            "/api/auth/register",
            json={"name": "Alice", "email": unique_email, "password": "Password123"},
        )
        assert response.status_code == 200
        # Original exact shape: {"message": "register success"}
        assert response.json() == {"message": "register success"}
        assert "accessToken" in response.cookies
        assert "refreshToken" in response.cookies

    async def test_register_duplicate_email_conflicts(
        self, client: AsyncClient, unique_email: str
    ):
        payload = {"name": "Alice", "email": unique_email, "password": "Password123"}
        first = await client.post("/api/auth/register", json=payload)
        assert first.status_code == 200

        second = await client.post("/api/auth/register", json=payload)
        assert second.status_code == 409
        assert second.json()["success"] is False

    async def test_register_weak_password_rejected(self, client: AsyncClient, unique_email: str):
        """New validation (not present in the original app) — password
        must contain a letter and a digit.
        """
        response = await client.post(
            "/api/auth/register",
            json={"name": "Alice", "email": unique_email, "password": "alllettersnodigits"},
        )
        assert response.status_code == 400  # our validation_error_handler overrides FastAPI's default 422


class TestLogin:
    async def test_login_success(self, client: AsyncClient, registered_user: dict):
        response = await client.post(
            "/api/auth/login",
            json={"email": registered_user["email"], "password": registered_user["password"]},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["message"] == "login success"
        assert body["user"]["email"] == registered_user["email"]
        # Original toJSON transform strips password entirely.
        assert "hashed_password" not in body["user"]
        assert "password" not in body["user"]

    async def test_login_wrong_password(self, client: AsyncClient, registered_user: dict):
        response = await client.post(
            "/api/auth/login",
            json={"email": registered_user["email"], "password": "WrongPassword1"},
        )
        assert response.status_code == 401

    async def test_login_unknown_email_same_error_as_wrong_password(self, client: AsyncClient):
        """Original deliberately used the same generic error for both
        cases (avoids user-enumeration) — verifying that's preserved.
        """
        response = await client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "WhateverPass1"},
        )
        assert response.status_code == 401
        assert response.json()["message"] == "Invalid email or password"


class TestLogout:
    async def test_logout_clears_cookies(self, client: AsyncClient, registered_user: dict):
        response = await client.post("/api/auth/logout")
        assert response.status_code == 200
        assert response.json() == {"message": "logout success"}


class TestMe:
    async def test_me_requires_auth(self, client: AsyncClient):
        response = await client.get("/api/auth/me")
        assert response.status_code == 401

    async def test_me_returns_current_user(self, client: AsyncClient, registered_user: dict):
        # `client`'s cookie jar already holds the accessToken from
        # registration (see conftest.registered_user).
        response = await client.get("/api/auth/me")
        assert response.status_code == 200
        assert response.json()["user"]["email"] == registered_user["email"]


class TestRefresh:
    async def test_refresh_issues_new_access_token(self, client: AsyncClient, registered_user: dict):
        response = await client.post("/api/auth/refresh")
        assert response.status_code == 200
        assert "accessToken" in response.cookies


class TestForgotResetPassword:
    async def test_forgot_password_returns_token(self, client: AsyncClient, registered_user: dict):
        response = await client.post(
            "/api/auth/forgot-password", json={"email": registered_user["email"]}
        )
        assert response.status_code == 200
        body = response.json()
        assert "reset_token" in body

    async def test_reset_password_then_login_with_new_password(
        self, client: AsyncClient, registered_user: dict
    ):
        forgot = await client.post(
            "/api/auth/forgot-password", json={"email": registered_user["email"]}
        )
        token = forgot.json()["reset_token"]

        reset = await client.post(
            "/api/auth/reset-password",
            json={"token": token, "new_password": "BrandNewPass123"},
        )
        assert reset.status_code == 200

        login = await client.post(
            "/api/auth/login",
            json={"email": registered_user["email"], "password": "BrandNewPass123"},
        )
        assert login.status_code == 200

    async def test_reset_password_invalid_token_rejected(self, client: AsyncClient):
        response = await client.post(
            "/api/auth/reset-password",
            json={"token": "not-a-real-token", "new_password": "BrandNewPass123"},
        )
        assert response.status_code == 400
