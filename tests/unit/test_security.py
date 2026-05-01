"""
Unit tests for app/core/security.py

Covers:
- hash_password: produces a bcrypt hash distinct from the plaintext
- verify_password: returns True for correct password, False for wrong one
- create_access_token: produces a decodable JWT with the expected claims
- decode_access_token: raises HTTP 401 for expired tokens
- decode_access_token: raises HTTP 401 for tampered/invalid tokens
"""

import time
from datetime import timedelta

import pytest
from fastapi import HTTPException
from jose import jwt

from app.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


# ---------------------------------------------------------------------------
# hash_password
# ---------------------------------------------------------------------------


def test_hash_password_is_not_plaintext():
    """The hash must differ from the original plaintext."""
    password = "supersecret"
    hashed = hash_password(password)
    assert hashed != password


def test_hash_password_produces_bcrypt_prefix():
    """passlib bcrypt hashes always start with $2b$."""
    hashed = hash_password("anypassword")
    assert hashed.startswith("$2b$")


def test_hash_password_uses_configured_rounds():
    """The hash should embed the BCRYPT_ROUNDS cost factor from settings."""
    hashed = hash_password("testpass")
    # bcrypt hash format: $2b$<rounds>$...
    rounds_in_hash = int(hashed.split("$")[2])
    assert rounds_in_hash == settings.BCRYPT_ROUNDS


def test_hash_password_different_hashes_for_same_input():
    """Two calls with the same password must produce different hashes (salt)."""
    password = "samepassword"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    assert hash1 != hash2


# ---------------------------------------------------------------------------
# verify_password
# ---------------------------------------------------------------------------


def test_verify_password_correct_password_returns_true():
    """verify_password must return True when the plaintext matches the hash."""
    password = "correctpassword"
    hashed = hash_password(password)
    assert verify_password(password, hashed) is True


def test_verify_password_wrong_password_returns_false():
    """verify_password must return False when the plaintext does not match."""
    hashed = hash_password("correctpassword")
    assert verify_password("wrongpassword", hashed) is False


def test_verify_password_empty_string_returns_false():
    """An empty string must not match a non-empty password hash."""
    hashed = hash_password("notempty")
    assert verify_password("", hashed) is False


# ---------------------------------------------------------------------------
# create_access_token
# ---------------------------------------------------------------------------


def test_create_access_token_returns_string():
    """create_access_token must return a non-empty string."""
    token = create_access_token({"user_id": 42, "role": "pengadaan"})
    assert isinstance(token, str)
    assert len(token) > 0


def test_create_access_token_payload_contains_user_id_and_role():
    """The decoded payload must include user_id and role from the input data."""
    token = create_access_token({"user_id": 7, "role": "ruangan"})
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert payload["user_id"] == 7
    assert payload["role"] == "ruangan"


def test_create_access_token_payload_contains_exp():
    """The decoded payload must include an exp (expiry) claim."""
    token = create_access_token({"user_id": 1, "role": "admin_central"})
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert "exp" in payload


def test_create_access_token_uses_configured_algorithm():
    """The token header must declare the algorithm from settings."""
    token = create_access_token({"user_id": 1, "role": "admin_central"})
    header = jwt.get_unverified_header(token)
    assert header["alg"] == settings.ALGORITHM


# ---------------------------------------------------------------------------
# decode_access_token
# ---------------------------------------------------------------------------


def test_decode_access_token_valid_token_returns_payload():
    """A freshly created token must decode successfully."""
    token = create_access_token({"user_id": 99, "role": "pengadaan"})
    payload = decode_access_token(token)
    assert payload["user_id"] == 99
    assert payload["role"] == "pengadaan"


def test_decode_access_token_expired_token_raises_401():
    """An expired token must raise HTTPException with status 401 and detail 'Token expired'."""
    # Create a token that expired 1 second ago by overriding ACCESS_TOKEN_EXPIRE_MINUTES
    from datetime import datetime, timezone

    expired_payload = {
        "user_id": 1,
        "role": "admin_central",
        "exp": datetime.now(tz=timezone.utc) - timedelta(seconds=1),
    }
    expired_token = jwt.encode(
        expired_payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )

    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(expired_token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Token expired"


def test_decode_access_token_tampered_token_raises_401():
    """A token with a modified signature must raise HTTPException 401 with 'Invalid token'."""
    token = create_access_token({"user_id": 1, "role": "admin_central"})
    # Corrupt the signature (last segment)
    parts = token.split(".")
    parts[-1] = parts[-1][:-4] + "XXXX"
    tampered_token = ".".join(parts)

    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(tampered_token)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"


def test_decode_access_token_completely_invalid_string_raises_401():
    """A random string that is not a JWT must raise HTTPException 401."""
    with pytest.raises(HTTPException) as exc_info:
        decode_access_token("not.a.valid.jwt.token")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"


def test_decode_access_token_wrong_secret_raises_401():
    """A token signed with a different secret must raise HTTPException 401."""
    token_with_wrong_secret = jwt.encode(
        {"user_id": 1, "role": "admin_central"},
        "completely-different-secret",
        algorithm=settings.ALGORITHM,
    )

    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(token_with_wrong_secret)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"
