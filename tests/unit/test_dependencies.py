"""
Unit tests for app/core/dependencies.py

Covers:
- get_current_user: returns User for a valid token with a matching active user
- get_current_user: raises HTTP 401 when token is missing user_id claim
- get_current_user: raises HTTP 401 when user does not exist in the database
- get_current_user: raises HTTP 401 when user is inactive
- require_role: returns the user when their role is in the allowed set
- require_role: raises HTTP 403 when the user's role is not in the allowed set
- require_role: accepts multiple roles and permits any of them
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.dependencies import get_current_user, require_role
from app.core.security import create_access_token
from app.models.user import UserRole


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(
    user_id: int = 1,
    role: UserRole = UserRole.PENGADAAN,
    is_active: bool = True,
) -> MagicMock:
    """Create a minimal mock User without triggering SQLAlchemy mapper setup.

    Using MagicMock avoids the need for a live database or the Division model
    to be fully configured, keeping these tests pure unit tests.
    """
    user = MagicMock()
    user.id = user_id
    user.name = "Test User"
    user.username = "testuser"
    user.password_hash = "hashed"
    user.role = role
    user.is_active = is_active
    return user


def _make_db_with_user(user: User | None) -> MagicMock:
    """Return a mock Session whose query chain resolves to *user*."""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = user
    return db


# ---------------------------------------------------------------------------
# get_current_user
# ---------------------------------------------------------------------------


def test_get_current_user_valid_token_returns_user():
    """A valid token for an active user must return that User object."""
    user = _make_user(user_id=42, role=UserRole.PENGADAAN)
    db = _make_db_with_user(user)
    token = create_access_token({"user_id": 42, "role": "pengadaan"})

    result = get_current_user(token=token, db=db)

    assert result is user


def test_get_current_user_missing_user_id_claim_raises_401():
    """A token without a user_id claim must raise HTTP 401."""
    token = create_access_token({"role": "pengadaan"})  # no user_id
    db = _make_db_with_user(None)

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=db)

    assert exc_info.value.status_code == 401


def test_get_current_user_user_not_found_raises_401():
    """When the user_id in the token does not match any DB row, raise HTTP 401."""
    db = _make_db_with_user(None)  # no user found
    token = create_access_token({"user_id": 999, "role": "pengadaan"})

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=db)

    assert exc_info.value.status_code == 401
    assert "not found or inactive" in exc_info.value.detail


def test_get_current_user_inactive_user_raises_401():
    """An inactive user must be rejected with HTTP 401."""
    user = _make_user(user_id=5, is_active=False)
    db = _make_db_with_user(user)
    token = create_access_token({"user_id": 5, "role": "pengadaan"})

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=token, db=db)

    assert exc_info.value.status_code == 401
    assert "not found or inactive" in exc_info.value.detail


def test_get_current_user_expired_token_raises_401():
    """An expired token must propagate the 401 from decode_access_token."""
    from datetime import datetime, timezone

    from jose import jwt

    from app.config import settings

    expired_payload = {
        "user_id": 1,
        "role": "pengadaan",
        "exp": datetime(2000, 1, 1, tzinfo=timezone.utc),
    }
    expired_token = jwt.encode(
        expired_payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    db = _make_db_with_user(_make_user())

    with pytest.raises(HTTPException) as exc_info:
        get_current_user(token=expired_token, db=db)

    assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# require_role
# ---------------------------------------------------------------------------


def test_require_role_matching_role_returns_user():
    """When the user's role is in the allowed set, the user is returned."""
    user = _make_user(role=UserRole.ADMIN_CENTRAL)
    checker = require_role(UserRole.ADMIN_CENTRAL)

    result = checker(current_user=user)

    assert result is user


def test_require_role_non_matching_role_raises_403():
    """When the user's role is NOT in the allowed set, HTTP 403 is raised."""
    user = _make_user(role=UserRole.RUANGAN)
    checker = require_role(UserRole.ADMIN_CENTRAL)

    with pytest.raises(HTTPException) as exc_info:
        checker(current_user=user)

    assert exc_info.value.status_code == 403
    assert "Forbidden" in exc_info.value.detail


def test_require_role_multiple_roles_permits_any():
    """require_role with multiple roles must accept any of them."""
    checker = require_role(UserRole.PENGADAAN, UserRole.RUANGAN)

    user_pengadaan = _make_user(role=UserRole.PENGADAAN)
    user_ruangan = _make_user(role=UserRole.RUANGAN)

    assert checker(current_user=user_pengadaan) is user_pengadaan
    assert checker(current_user=user_ruangan) is user_ruangan


def test_require_role_multiple_roles_rejects_excluded_role():
    """A role not in the allowed set must still be rejected even with multiple roles."""
    checker = require_role(UserRole.PENGADAAN, UserRole.RUANGAN)
    user = _make_user(role=UserRole.ADMIN_CENTRAL)

    with pytest.raises(HTTPException) as exc_info:
        checker(current_user=user)

    assert exc_info.value.status_code == 403


def test_require_role_returns_callable():
    """require_role must return a callable (the inner dependency function)."""
    checker = require_role(UserRole.ADMIN_CENTRAL)
    assert callable(checker)


def test_require_role_each_role_independently():
    """Each UserRole value must be accepted when it is the sole allowed role."""
    for role in UserRole:
        user = _make_user(role=role)
        checker = require_role(role)
        result = checker(current_user=user)
        assert result is user
