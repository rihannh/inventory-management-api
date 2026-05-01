"""
Unit tests for app/services/audit_service.py

Covers:
- AuditService.log: stages an AuditLog entry in the session without committing
- AuditService.log: the staged entry carries the correct field values
- AuditService.log: multiple calls stage multiple independent entries

Note: AuditLog is patched to avoid triggering SQLAlchemy mapper configuration
for models that are not yet defined (e.g. Item), keeping these tests purely
unit-level without any database dependency.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.services.audit_service import AuditService


@pytest.fixture()
def service() -> AuditService:
    return AuditService()


@pytest.fixture()
def mock_db() -> MagicMock:
    """A lightweight mock that records calls to db.add() and db.commit()."""
    return MagicMock()


# ---------------------------------------------------------------------------
# Staging behaviour
# ---------------------------------------------------------------------------


def test_log_calls_db_add_once(service: AuditService, mock_db: MagicMock) -> None:
    """log() must call db.add() exactly once."""
    with patch("app.services.audit_service.AuditLog") as MockAuditLog:
        service.log(mock_db, user_id=1, action="TEST_ACTION", description="desc")
    assert mock_db.add.call_count == 1


def test_log_does_not_call_db_commit(service: AuditService, mock_db: MagicMock) -> None:
    """log() must NOT call db.commit() — committing is the caller's responsibility."""
    with patch("app.services.audit_service.AuditLog"):
        service.log(mock_db, user_id=1, action="TEST_ACTION", description="desc")
    mock_db.commit.assert_not_called()


def test_log_adds_audit_log_instance(service: AuditService, mock_db: MagicMock) -> None:
    """The object passed to db.add() must be the AuditLog instance created by the service."""
    with patch("app.services.audit_service.AuditLog") as MockAuditLog:
        fake_entry = MagicMock()
        MockAuditLog.return_value = fake_entry
        service.log(mock_db, user_id=5, action="SOME_ACTION", description="something happened")

    mock_db.add.assert_called_once_with(fake_entry)


# ---------------------------------------------------------------------------
# Field values passed to AuditLog constructor
# ---------------------------------------------------------------------------


def test_log_sets_correct_user_id(service: AuditService, mock_db: MagicMock) -> None:
    with patch("app.services.audit_service.AuditLog") as MockAuditLog:
        service.log(mock_db, user_id=42, action="ACTION", description="desc")
    MockAuditLog.assert_called_once()
    _, kwargs = MockAuditLog.call_args
    assert kwargs["user_id"] == 42


def test_log_sets_correct_action(service: AuditService, mock_db: MagicMock) -> None:
    with patch("app.services.audit_service.AuditLog") as MockAuditLog:
        service.log(mock_db, user_id=1, action="REQUEST_APPROVED", description="desc")
    _, kwargs = MockAuditLog.call_args
    assert kwargs["action"] == "REQUEST_APPROVED"


def test_log_sets_correct_description(service: AuditService, mock_db: MagicMock) -> None:
    with patch("app.services.audit_service.AuditLog") as MockAuditLog:
        service.log(mock_db, user_id=1, action="ACTION", description="Request #7 approved")
    _, kwargs = MockAuditLog.call_args
    assert kwargs["description"] == "Request #7 approved"


# ---------------------------------------------------------------------------
# Multiple calls
# ---------------------------------------------------------------------------


def test_log_multiple_calls_add_separate_entries(
    service: AuditService, mock_db: MagicMock
) -> None:
    """Each call to log() must stage a distinct AuditLog entry."""
    with patch("app.services.audit_service.AuditLog") as MockAuditLog:
        first_entry = MagicMock()
        second_entry = MagicMock()
        MockAuditLog.side_effect = [first_entry, second_entry]

        service.log(mock_db, user_id=1, action="ACTION_A", description="first")
        service.log(mock_db, user_id=2, action="ACTION_B", description="second")

    assert mock_db.add.call_count == 2
    assert mock_db.add.call_args_list[0][0][0] is first_entry
    assert mock_db.add.call_args_list[1][0][0] is second_entry
