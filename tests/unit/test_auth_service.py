"""
Unit tests for app/services/auth_service.py

Covers:
- login: valid credentials → returns access_token + token_type "bearer"
- login: unknown username → raises HTTP 401
- login: inactive user → raises HTTP 401
- login: wrong password → raises HTTP 401
- login: JWT payload contains user_id, role, and exp
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from jose import jwt

from app.config import settings
from app.core.security import hash_password
from app.models.user import UserRole
from app.services.auth_service import AuthService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(
    user_id: int = 1,
    username: str = "testuser",
    password: str = "secret",
    role: UserRole = UserRole.PENGADAAN,
    is_active: bool = True,
) -> SimpleNamespace:
    """Build a plain user-like object without triggering SQLAlchemy mapper init."""
    return SimpleNamespace(
        id=user_id,
        username=username,
        password_hash=hash_password(password),
        role=role,
        is_active=is_active,
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def service() -> AuthService:
    return AuthService()


@pytest.fixture()
def mock_db() -> MagicMock:
    return MagicMock()


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


def test_login_valid_credentials_returns_token_dict(service, mock_db, monkeypatch):
    """Valid username + password → dict with access_token and token_type 'bearer'."""
    user = _make_user(user_id=5, username="alice", password="pass123", role=UserRole.ADMIN_CENTRAL)

    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: user)

    result = service.login(mock_db, "alice", "pass123")

    assert "access_token" in result
    assert result["token_type"] == "bearer"
    assert isinstance(result["access_token"], str)
    assert len(result["access_token"]) > 0


def test_login_valid_credentials_token_contains_user_id_and_role(service, mock_db, monkeypatch):
    """JWT payload must include user_id and role matching the authenticated user."""
    user = _make_user(user_id=7, username="bob", password="mypassword", role=UserRole.RUANGAN)

    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: user)

    result = service.login(mock_db, "bob", "mypassword")

    payload = jwt.decode(
        result["access_token"],
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert payload["user_id"] == 7
    assert payload["role"] == UserRole.RUANGAN.value


def test_login_valid_credentials_token_contains_exp(service, mock_db, monkeypatch):
    """JWT payload must include an exp (expiry) claim."""
    user = _make_user(user_id=3, username="carol", password="pw", role=UserRole.PENGADAAN)

    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: user)

    result = service.login(mock_db, "carol", "pw")

    payload = jwt.decode(
        result["access_token"],
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert "exp" in payload


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


def test_login_unknown_username_raises_401(service, mock_db, monkeypatch):
    """Username not found in DB → HTTP 401."""
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: None)

    with pytest.raises(HTTPException) as exc_info:
        service.login(mock_db, "nobody", "anypassword")

    assert exc_info.value.status_code == 401


def test_login_inactive_user_raises_401(service, mock_db, monkeypatch):
    """Inactive user → HTTP 401 even with correct password."""
    user = _make_user(username="dave", password="pw", is_active=False)

    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: user)

    with pytest.raises(HTTPException) as exc_info:
        service.login(mock_db, "dave", "pw")

    assert exc_info.value.status_code == 401


def test_login_wrong_password_raises_401(service, mock_db, monkeypatch):
    """Correct username but wrong password → HTTP 401."""
    user = _make_user(username="eve", password="correctpassword")

    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: user)

    with pytest.raises(HTTPException) as exc_info:
        service.login(mock_db, "eve", "wrongpassword")

    assert exc_info.value.status_code == 401


def test_login_error_message_does_not_distinguish_user_vs_password(service, mock_db, monkeypatch):
    """Both 'user not found' and 'wrong password' should return the same detail message
    to prevent username enumeration attacks."""
    # Unknown user
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: None)
    with pytest.raises(HTTPException) as exc_unknown:
        service.login(mock_db, "ghost", "pw")

    # Wrong password
    user = _make_user(username="real", password="correct")
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: user)
    with pytest.raises(HTTPException) as exc_wrong_pw:
        service.login(mock_db, "real", "wrong")

    assert exc_unknown.value.detail == exc_wrong_pw.value.detail
