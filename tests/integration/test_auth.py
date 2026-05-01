"""
Integration tests for authentication endpoints.

Tests cover:
- Login dengan kredensial valid → HTTP 200 + token
- Login dengan password salah → HTTP 401
- Login dengan username tidak ada → HTTP 401
- Akses endpoint protected tanpa token → HTTP 401
- Akses endpoint protected dengan token expired → HTTP 401
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole

LOGIN_URL = "/api/v1/auth/login"
PROTECTED_URL = "/api/v1/users"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _create_admin_user(db: Session, username: str = "admin_test") -> User:
    """Create an active ADMIN_CENTRAL user in the test database."""
    user = User(
        name="Admin Test",
        username=username,
        password_hash=hash_password("secret123"),
        role=UserRole.ADMIN_CENTRAL,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _make_expired_token(user: User) -> str:
    """Create a JWT token with an expiry time in the past."""
    payload = {
        "user_id": user.id,
        "role": user.role.value,
        "exp": datetime.now(tz=timezone.utc) - timedelta(minutes=30),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


# ---------------------------------------------------------------------------
# Tests: login endpoint
# ---------------------------------------------------------------------------


class TestLogin:
    def test_login_valid_credentials_returns_200_and_token(
        self, client: TestClient, test_db: Session
    ):
        """Login dengan kredensial valid harus mengembalikan HTTP 200 dan access token."""
        _create_admin_user(test_db, username="valid_user")

        response = client.post(
            LOGIN_URL,
            json={"username": "valid_user", "password": "secret123"},
        )

        assert response.status_code == 200
        body = response.json()
        assert "access_token" in body
        assert body["token_type"] == "bearer"
        assert len(body["access_token"]) > 0

    def test_login_wrong_password_returns_401(
        self, client: TestClient, test_db: Session
    ):
        """Login dengan password salah harus mengembalikan HTTP 401."""
        _create_admin_user(test_db, username="user_wrong_pw")

        response = client.post(
            LOGIN_URL,
            json={"username": "user_wrong_pw", "password": "wrongpassword"},
        )

        assert response.status_code == 401

    def test_login_nonexistent_username_returns_401(
        self, client: TestClient, test_db: Session
    ):
        """Login dengan username yang tidak ada harus mengembalikan HTTP 401."""
        response = client.post(
            LOGIN_URL,
            json={"username": "ghost_user", "password": "anypassword"},
        )

        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Tests: protected endpoint access
# ---------------------------------------------------------------------------


class TestProtectedEndpoint:
    def test_access_without_token_returns_401(
        self, client: TestClient, test_db: Session
    ):
        """Akses endpoint protected tanpa token harus mengembalikan HTTP 401."""
        response = client.get(PROTECTED_URL)

        assert response.status_code == 401

    def test_access_with_expired_token_returns_401(
        self, client: TestClient, test_db: Session
    ):
        """Akses endpoint protected dengan token expired harus mengembalikan HTTP 401."""
        user = _create_admin_user(test_db, username="expired_token_user")
        expired_token = _make_expired_token(user)

        response = client.get(
            PROTECTED_URL,
            headers={"Authorization": f"Bearer {expired_token}"},
        )

        assert response.status_code == 401
