"""Unit tests: app/core/security.py.

No MERN equivalent — the original app had zero tests.
"""

import time
import uuid

import pytest

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    generate_reset_token,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_is_not_plaintext(self):
        hashed = hash_password("MySecret123")
        assert hashed != "MySecret123"

    def test_verify_correct_password(self):
        hashed = hash_password("MySecret123")
        assert verify_password("MySecret123", hashed) is True

    def test_verify_incorrect_password(self):
        hashed = hash_password("MySecret123")
        assert verify_password("WrongPassword", hashed) is False

    def test_same_password_hashes_differently(self):
        """bcrypt uses a random salt per hash — two hashes of the same
        password must differ (this is what makes rainbow-table attacks
        infeasible)."""
        h1 = hash_password("MySecret123")
        h2 = hash_password("MySecret123")
        assert h1 != h2


class TestAccessToken:
    def test_round_trip(self):
        user_id = uuid.uuid4()
        token = create_access_token(user_id)
        assert decode_access_token(token) == user_id

    def test_invalid_token_raises(self):
        with pytest.raises(UnauthorizedError):
            decode_access_token("not-a-real-token")

    def test_refresh_token_rejected_by_access_decoder(self):
        """An access-token decoder must reject a well-formed REFRESH
        token — the `type` claim check exists specifically to prevent a
        stolen refresh token from being replayed as an access token.
        """
        user_id = uuid.uuid4()
        refresh = create_refresh_token(user_id)
        with pytest.raises(UnauthorizedError):
            decode_access_token(refresh)


class TestRefreshToken:
    def test_round_trip(self):
        user_id = uuid.uuid4()
        token = create_refresh_token(user_id)
        assert decode_refresh_token(token) == user_id

    def test_access_token_rejected_by_refresh_decoder(self):
        user_id = uuid.uuid4()
        access = create_access_token(user_id)
        with pytest.raises(UnauthorizedError):
            decode_refresh_token(access)


class TestResetToken:
    def test_generates_nonempty_string(self):
        token = generate_reset_token()
        assert isinstance(token, str)
        assert len(token) > 20

    def test_generates_unique_tokens(self):
        assert generate_reset_token() != generate_reset_token()
