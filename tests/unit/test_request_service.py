"""
Unit tests for app/services/request_service.py

Covers:
- State machine: all valid transitions succeed
- State machine: all invalid transitions raise HTTPException 400
- Terminal states: COMPLETED and REJECTED cannot be transitioned out of
- _generate_secure_pin(): returns a 4-character numeric string in "0000"–"9999"
"""

import pytest
from fastapi import HTTPException

from app.models.request import RequestStatus
from app.services.request_service import VALID_TRANSITIONS, RequestService


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def service() -> RequestService:
    return RequestService()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

ALL_STATUSES = list(RequestStatus)


# ---------------------------------------------------------------------------
# Valid transitions — must NOT raise
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "current, target",
    [
        (RequestStatus.REQUESTED, RequestStatus.PENDING),
        (RequestStatus.REQUESTED, RequestStatus.APPROVED),
        (RequestStatus.REQUESTED, RequestStatus.REJECTED),
        (RequestStatus.PENDING, RequestStatus.APPROVED),
        (RequestStatus.PENDING, RequestStatus.REJECTED),
        (RequestStatus.APPROVED, RequestStatus.COMPLETED),
    ],
)
def test_valid_transitions_do_not_raise(service, current, target):
    """Every transition listed in VALID_TRANSITIONS must succeed without error."""
    # Should not raise any exception
    service._validate_transition(current, target)


# ---------------------------------------------------------------------------
# Invalid transitions — must raise HTTPException 400
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "current, target",
    [
        # REQUESTED cannot go to COMPLETED
        (RequestStatus.REQUESTED, RequestStatus.COMPLETED),
        # PENDING cannot go to REQUESTED or COMPLETED
        (RequestStatus.PENDING, RequestStatus.REQUESTED),
        (RequestStatus.PENDING, RequestStatus.COMPLETED),
        # APPROVED cannot go back to REQUESTED, PENDING, or REJECTED
        (RequestStatus.APPROVED, RequestStatus.REQUESTED),
        (RequestStatus.APPROVED, RequestStatus.PENDING),
        (RequestStatus.APPROVED, RequestStatus.REJECTED),
        # COMPLETED is terminal — no outgoing transitions
        (RequestStatus.COMPLETED, RequestStatus.REQUESTED),
        (RequestStatus.COMPLETED, RequestStatus.PENDING),
        (RequestStatus.COMPLETED, RequestStatus.APPROVED),
        (RequestStatus.COMPLETED, RequestStatus.REJECTED),
        # REJECTED is terminal — no outgoing transitions
        (RequestStatus.REJECTED, RequestStatus.REQUESTED),
        (RequestStatus.REJECTED, RequestStatus.PENDING),
        (RequestStatus.REJECTED, RequestStatus.APPROVED),
        (RequestStatus.REJECTED, RequestStatus.COMPLETED),
    ],
)
def test_invalid_transitions_raise_http_400(service, current, target):
    """Every transition NOT in VALID_TRANSITIONS must raise HTTPException 400."""
    with pytest.raises(HTTPException) as exc_info:
        service._validate_transition(current, target)

    assert exc_info.value.status_code == 400


# ---------------------------------------------------------------------------
# Terminal state: COMPLETED
# ---------------------------------------------------------------------------


def test_completed_is_terminal_cannot_transition_to_any_status(service):
    """COMPLETED is a terminal state — transitioning to any status must raise 400."""
    for target in ALL_STATUSES:
        with pytest.raises(HTTPException) as exc_info:
            service._validate_transition(RequestStatus.COMPLETED, target)
        assert exc_info.value.status_code == 400


def test_completed_has_empty_valid_transitions():
    """VALID_TRANSITIONS for COMPLETED must be an empty list."""
    assert VALID_TRANSITIONS[RequestStatus.COMPLETED] == []


# ---------------------------------------------------------------------------
# Terminal state: REJECTED
# ---------------------------------------------------------------------------


def test_rejected_is_terminal_cannot_transition_to_any_status(service):
    """REJECTED is a terminal state — transitioning to any status must raise 400."""
    for target in ALL_STATUSES:
        with pytest.raises(HTTPException) as exc_info:
            service._validate_transition(RequestStatus.REJECTED, target)
        assert exc_info.value.status_code == 400


def test_rejected_has_empty_valid_transitions():
    """VALID_TRANSITIONS for REJECTED must be an empty list."""
    assert VALID_TRANSITIONS[RequestStatus.REJECTED] == []


# ---------------------------------------------------------------------------
# _generate_secure_pin(): format validation
# ---------------------------------------------------------------------------


def test_generate_secure_pin_returns_string(service):
    """_generate_secure_pin() must return a str."""
    pin = service._generate_secure_pin()
    assert isinstance(pin, str)


def test_generate_secure_pin_is_4_characters(service):
    """_generate_secure_pin() must return exactly 4 characters."""
    pin = service._generate_secure_pin()
    assert len(pin) == 4


def test_generate_secure_pin_is_numeric(service):
    """_generate_secure_pin() must consist entirely of digit characters."""
    pin = service._generate_secure_pin()
    assert pin.isdigit(), f"PIN '{pin}' contains non-digit characters"


def test_generate_secure_pin_in_valid_range(service):
    """_generate_secure_pin() must represent a value between 0000 and 9999 inclusive."""
    pin = service._generate_secure_pin()
    value = int(pin)
    assert 0 <= value <= 9999


def test_generate_secure_pin_zero_padded(service):
    """_generate_secure_pin() must zero-pad values below 1000 to 4 digits."""
    # Run many times to increase the chance of hitting a low value
    pins = [service._generate_secure_pin() for _ in range(200)]
    for pin in pins:
        assert len(pin) == 4, f"PIN '{pin}' is not 4 characters"
        assert pin.isdigit(), f"PIN '{pin}' contains non-digit characters"


def test_generate_secure_pin_range_across_many_calls(service):
    """All generated PINs across many calls must stay within '0000'–'9999'."""
    for _ in range(100):
        pin = service._generate_secure_pin()
        assert len(pin) == 4
        assert pin.isdigit()
        assert "0000" <= pin <= "9999"
