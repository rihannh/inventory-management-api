"""Unit tests for global exception handlers (task 4.3)."""

import asyncio
import json
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.core.exceptions import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)


def run(coro):
    """Helper to run a coroutine synchronously in tests."""
    return asyncio.run(coro)


def make_request(method: str = "GET", path: str = "/test"):
    """Create a minimal mock Request object."""
    request = MagicMock()
    request.method = method
    request.url.path = path
    return request


def _make_validation_error() -> RequestValidationError:
    """Build a real RequestValidationError via pydantic."""
    from pydantic import BaseModel

    class _Schema(BaseModel):
        name: str
        age: int

    try:
        _Schema(name=123, age="not-a-number")  # type: ignore[arg-type]
    except ValidationError as exc:
        return RequestValidationError(exc.errors())
    raise AssertionError("Expected ValidationError was not raised")


# ---------------------------------------------------------------------------
# http_exception_handler
# ---------------------------------------------------------------------------


def test_http_exception_handler_returns_correct_status():
    request = make_request()
    exc = HTTPException(status_code=404, detail="Not found")
    response = run(http_exception_handler(request, exc))
    assert response.status_code == 404


def test_http_exception_handler_returns_detail_json():
    request = make_request()
    exc = HTTPException(status_code=403, detail="Forbidden")
    response = run(http_exception_handler(request, exc))
    body = json.loads(response.body)
    assert body == {"detail": "Forbidden"}


def test_http_exception_handler_preserves_custom_detail():
    request = make_request()
    exc = HTTPException(status_code=401, detail="Token expired")
    response = run(http_exception_handler(request, exc))
    body = json.loads(response.body)
    assert body["detail"] == "Token expired"


def test_http_exception_handler_various_status_codes():
    for status_code in (400, 401, 403, 404, 409, 422):
        request = make_request()
        exc = HTTPException(status_code=status_code, detail="error")
        response = run(http_exception_handler(request, exc))
        assert response.status_code == status_code


# ---------------------------------------------------------------------------
# validation_exception_handler
# ---------------------------------------------------------------------------


def test_validation_exception_handler_returns_422():
    request = make_request()
    exc = _make_validation_error()
    response = run(validation_exception_handler(request, exc))
    assert response.status_code == 422


def test_validation_exception_handler_returns_detail_list():
    request = make_request()
    exc = _make_validation_error()
    response = run(validation_exception_handler(request, exc))
    body = json.loads(response.body)
    assert "detail" in body
    assert isinstance(body["detail"], list)
    assert len(body["detail"]) > 0


def test_validation_exception_handler_detail_contains_field_info():
    request = make_request()
    exc = _make_validation_error()
    response = run(validation_exception_handler(request, exc))
    body = json.loads(response.body)
    # Each error entry should have at least 'loc' and 'msg' keys
    for error in body["detail"]:
        assert "loc" in error
        assert "msg" in error


# ---------------------------------------------------------------------------
# unhandled_exception_handler
# ---------------------------------------------------------------------------


def test_unhandled_exception_handler_returns_500():
    request = make_request()
    exc = RuntimeError("Something went very wrong")
    response = run(unhandled_exception_handler(request, exc))
    assert response.status_code == 500


def test_unhandled_exception_handler_hides_stack_trace():
    request = make_request()
    exc = RuntimeError("secret internal error details")
    response = run(unhandled_exception_handler(request, exc))
    body = json.loads(response.body)
    # Must not expose the original exception message
    assert "secret internal error details" not in str(body)
    assert body == {"detail": "Internal server error"}


def test_unhandled_exception_handler_generic_message():
    request = make_request()
    exc = Exception("any error")
    response = run(unhandled_exception_handler(request, exc))
    body = json.loads(response.body)
    assert body["detail"] == "Internal server error"


def test_unhandled_exception_handler_various_exception_types():
    """Catch-all must handle any exception type with HTTP 500."""
    for exc in (ValueError("v"), KeyError("k"), TypeError("t"), Exception("e")):
        request = make_request()
        response = run(unhandled_exception_handler(request, exc))
        assert response.status_code == 500
        body = json.loads(response.body)
        assert body == {"detail": "Internal server error"}
