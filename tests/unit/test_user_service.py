"""
Unit tests for app/services/user_service.py

Covers:
- create_user: success → returns User with hashed password
- create_user: duplicate username → raises HTTP 409
- get_user: found → returns User
- get_user: not found → raises HTTP 404
- get_all_users: returns list from repository
- update_user: success → returns updated User
- update_user: not found → raises HTTP 404
- update_user: username conflict → raises HTTP 409
- update_user: password is hashed when provided
- delete_user: success → returns True
- delete_user: not found → raises HTTP 404
- audit log is called on every mutating operation
- db.commit() is called on every mutating operation
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import pytest
from fastapi import HTTPException

from app.models.user import UserRole
from app.schemas.user import UserCreate, UserUpdate
from app.services.user_service import UserService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(
    user_id: int = 1,
    name: str = "Test User",
    username: str = "testuser",
    password_hash: str = "hashed_pw",
    role: UserRole = UserRole.RUANGAN,
    division_id: int | None = None,
    is_active: bool = True,
) -> SimpleNamespace:
    """Build a plain user-like object without triggering SQLAlchemy mapper init."""
    return SimpleNamespace(
        id=user_id,
        name=name,
        username=username,
        password_hash=password_hash,
        role=role,
        division_id=division_id,
        is_active=is_active,
    )


def _make_current_user(user_id: int = 99, username: str = "admin") -> SimpleNamespace:
    return SimpleNamespace(id=user_id, username=username)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def service() -> UserService:
    return UserService()


@pytest.fixture()
def mock_db() -> MagicMock:
    return MagicMock()


@pytest.fixture()
def current_user() -> SimpleNamespace:
    return _make_current_user()


# ---------------------------------------------------------------------------
# create_user
# ---------------------------------------------------------------------------


def test_create_user_success_returns_user(service, mock_db, current_user, monkeypatch):
    """Valid data with unique username → creates and returns the user."""
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: None)
    monkeypatch.setattr(service._user_repo, "create", lambda db, user: user)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())

    created_user = _make_user(user_id=10, username="newuser")
    mock_db.refresh.side_effect = lambda u: None

    data = UserCreate(
        name="New User",
        username="newuser",
        password="plaintext",
        role=UserRole.RUANGAN,
    )

    with patch("app.services.user_service.User") as MockUser, \
         patch("app.services.user_service.hash_password", return_value="hashed") as mock_hash:
        MockUser.return_value = created_user
        result = service.create_user(mock_db, data, current_user)

    assert result is created_user
    mock_hash.assert_called_once_with("plaintext")


def test_create_user_duplicate_username_raises_409(service, mock_db, current_user, monkeypatch):
    """Username already taken → HTTP 409."""
    existing = _make_user(username="taken")
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: existing)

    data = UserCreate(
        name="Another User",
        username="taken",
        password="pw",
        role=UserRole.RUANGAN,
    )

    with pytest.raises(HTTPException) as exc_info:
        service.create_user(mock_db, data, current_user)

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Username already exists"


def test_create_user_calls_audit_log(service, mock_db, current_user, monkeypatch):
    """create_user must call audit_service.log once."""
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: None)
    monkeypatch.setattr(service._user_repo, "create", lambda db, user: user)

    created_user = _make_user(username="newuser")
    mock_db.refresh.side_effect = lambda u: None

    data = UserCreate(
        name="New User",
        username="newuser",
        password="pw",
        role=UserRole.RUANGAN,
    )

    audit_mock = MagicMock()
    monkeypatch.setattr(service._audit_service, "log", audit_mock)

    with patch("app.services.user_service.User") as MockUser, \
         patch("app.services.user_service.hash_password", return_value="hashed"):
        MockUser.return_value = created_user
        service.create_user(mock_db, data, current_user)

    audit_mock.assert_called_once()
    call_kwargs = audit_mock.call_args
    assert call_kwargs.kwargs["action"] == "USER_CREATED"
    assert call_kwargs.kwargs["user_id"] == current_user.id


def test_create_user_calls_db_commit(service, mock_db, current_user, monkeypatch):
    """create_user must commit the transaction."""
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: None)
    monkeypatch.setattr(service._user_repo, "create", lambda db, user: user)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())

    created_user = _make_user(username="newuser")
    mock_db.refresh.side_effect = lambda u: None

    data = UserCreate(
        name="New User",
        username="newuser",
        password="pw",
        role=UserRole.RUANGAN,
    )

    with patch("app.services.user_service.User") as MockUser, \
         patch("app.services.user_service.hash_password", return_value="hashed"):
        MockUser.return_value = created_user
        service.create_user(mock_db, data, current_user)

    mock_db.commit.assert_called_once()


# ---------------------------------------------------------------------------
# get_user
# ---------------------------------------------------------------------------


def test_get_user_found_returns_user(service, mock_db, monkeypatch):
    """Existing user_id → returns the User."""
    user = _make_user(user_id=5)
    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)

    result = service.get_user(mock_db, 5)

    assert result is user


def test_get_user_not_found_raises_404(service, mock_db, monkeypatch):
    """Non-existent user_id → HTTP 404."""
    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: None)

    with pytest.raises(HTTPException) as exc_info:
        service.get_user(mock_db, 999)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "User not found"


# ---------------------------------------------------------------------------
# get_all_users
# ---------------------------------------------------------------------------


def test_get_all_users_returns_list(service, mock_db, monkeypatch):
    """get_all_users returns whatever the repository returns."""
    users = [_make_user(user_id=i) for i in range(3)]
    monkeypatch.setattr(service._user_repo, "get_all", lambda db: users)

    result = service.get_all_users(mock_db)

    assert result == users
    assert len(result) == 3


def test_get_all_users_empty_list(service, mock_db, monkeypatch):
    """get_all_users returns empty list when no users exist."""
    monkeypatch.setattr(service._user_repo, "get_all", lambda db: [])

    result = service.get_all_users(mock_db)

    assert result == []


# ---------------------------------------------------------------------------
# update_user
# ---------------------------------------------------------------------------


def test_update_user_success_returns_updated_user(service, mock_db, current_user, monkeypatch):
    """Valid update → returns the updated user."""
    user = _make_user(user_id=3, username="original")
    updated_user = _make_user(user_id=3, username="original", name="Updated Name")

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "update", lambda db, uid, fields: updated_user)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())
    mock_db.refresh.side_effect = lambda u: None

    data = UserUpdate(name="Updated Name")
    result = service.update_user(mock_db, 3, data, current_user)

    assert result is updated_user


def test_update_user_not_found_raises_404(service, mock_db, current_user, monkeypatch):
    """Non-existent user_id → HTTP 404."""
    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: None)

    data = UserUpdate(name="New Name")

    with pytest.raises(HTTPException) as exc_info:
        service.update_user(mock_db, 999, data, current_user)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "User not found"


def test_update_user_username_conflict_raises_409(service, mock_db, current_user, monkeypatch):
    """New username already taken by another user → HTTP 409."""
    user = _make_user(user_id=3, username="original")
    other_user = _make_user(user_id=7, username="taken")

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "get_by_username", lambda db, u: other_user)

    data = UserUpdate(username="taken")

    with pytest.raises(HTTPException) as exc_info:
        service.update_user(mock_db, 3, data, current_user)

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Username already exists"


def test_update_user_same_username_no_conflict(service, mock_db, current_user, monkeypatch):
    """Updating with the same username (no change) should not raise 409."""
    user = _make_user(user_id=3, username="sameuser")
    updated_user = _make_user(user_id=3, username="sameuser")

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "update", lambda db, uid, fields: updated_user)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())
    mock_db.refresh.side_effect = lambda u: None

    data = UserUpdate(username="sameuser")
    result = service.update_user(mock_db, 3, data, current_user)

    assert result is updated_user


def test_update_user_password_is_hashed(service, mock_db, current_user, monkeypatch):
    """When password is in update data, it must be hashed before storing."""
    user = _make_user(user_id=3, username="user3")
    updated_user = _make_user(user_id=3)

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())
    mock_db.refresh.side_effect = lambda u: None

    captured_fields: dict = {}

    def capture_update(db, uid, fields):
        captured_fields.update(fields)
        return updated_user

    monkeypatch.setattr(service._user_repo, "update", capture_update)

    data = UserUpdate(password="newplaintext")

    with patch("app.services.user_service.hash_password", return_value="newhash") as mock_hash:
        service.update_user(mock_db, 3, data, current_user)

    mock_hash.assert_called_once_with("newplaintext")
    assert "password_hash" in captured_fields
    assert captured_fields["password_hash"] == "newhash"
    assert "password" not in captured_fields


def test_update_user_calls_audit_log(service, mock_db, current_user, monkeypatch):
    """update_user must call audit_service.log once with USER_UPDATED action."""
    user = _make_user(user_id=3, username="user3")
    updated_user = _make_user(user_id=3)

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "update", lambda db, uid, fields: updated_user)
    mock_db.refresh.side_effect = lambda u: None

    audit_mock = MagicMock()
    monkeypatch.setattr(service._audit_service, "log", audit_mock)

    data = UserUpdate(name="New Name")
    service.update_user(mock_db, 3, data, current_user)

    audit_mock.assert_called_once()
    call_kwargs = audit_mock.call_args
    assert call_kwargs.kwargs["action"] == "USER_UPDATED"
    assert call_kwargs.kwargs["user_id"] == current_user.id


def test_update_user_calls_db_commit(service, mock_db, current_user, monkeypatch):
    """update_user must commit the transaction."""
    user = _make_user(user_id=3, username="user3")
    updated_user = _make_user(user_id=3)

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "update", lambda db, uid, fields: updated_user)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())
    mock_db.refresh.side_effect = lambda u: None

    data = UserUpdate(name="New Name")
    service.update_user(mock_db, 3, data, current_user)

    mock_db.commit.assert_called_once()


# ---------------------------------------------------------------------------
# delete_user
# ---------------------------------------------------------------------------


def test_delete_user_success_returns_true(service, mock_db, current_user, monkeypatch):
    """Existing user → deletes and returns True."""
    user = _make_user(user_id=5)

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "delete", lambda db, uid: True)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())

    result = service.delete_user(mock_db, 5, current_user)

    assert result is True


def test_delete_user_not_found_raises_404(service, mock_db, current_user, monkeypatch):
    """Non-existent user_id → HTTP 404."""
    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: None)

    with pytest.raises(HTTPException) as exc_info:
        service.delete_user(mock_db, 999, current_user)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "User not found"


def test_delete_user_calls_audit_log(service, mock_db, current_user, monkeypatch):
    """delete_user must call audit_service.log once with USER_DELETED action."""
    user = _make_user(user_id=5)

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "delete", lambda db, uid: True)

    audit_mock = MagicMock()
    monkeypatch.setattr(service._audit_service, "log", audit_mock)

    service.delete_user(mock_db, 5, current_user)

    audit_mock.assert_called_once()
    call_kwargs = audit_mock.call_args
    assert call_kwargs.kwargs["action"] == "USER_DELETED"
    assert call_kwargs.kwargs["user_id"] == current_user.id


def test_delete_user_calls_db_commit(service, mock_db, current_user, monkeypatch):
    """delete_user must commit the transaction."""
    user = _make_user(user_id=5)

    monkeypatch.setattr(service._user_repo, "get_by_id", lambda db, uid: user)
    monkeypatch.setattr(service._user_repo, "delete", lambda db, uid: True)
    monkeypatch.setattr(service._audit_service, "log", MagicMock())

    service.delete_user(mock_db, 5, current_user)

    mock_db.commit.assert_called_once()
