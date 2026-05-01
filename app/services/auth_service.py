"""
Service layer for authentication.

Provides login logic: credential verification and JWT token generation.
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.repositories.user_repository import UserRepository


class AuthService:
    """Handles authentication business logic."""

    def __init__(self) -> None:
        self._user_repo = UserRepository()

    def login(self, db: Session, username: str, password: str) -> dict[str, str]:
        """Verify credentials and return a JWT access token.

        Steps:
        1. Look up the user by username via UserRepository.
        2. Raise HTTP 401 if the user is not found or is inactive.
        3. Verify the provided password against the stored hash.
        4. Raise HTTP 401 if the password is incorrect.
        5. Create a JWT token with ``user_id`` and ``role`` claims.
        6. Return ``{"access_token": <token>, "token_type": "bearer"}``.

        Args:
            db: Active SQLAlchemy session.
            username: The username submitted by the client.
            password: The plaintext password submitted by the client.

        Returns:
            A dict with ``access_token`` (JWT string) and ``token_type`` ("bearer").

        Raises:
            HTTPException 401: If the username is not found, the user is
                               inactive, or the password does not match.
        """
        user = self._user_repo.get_by_username(db, username)

        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Username atau password salah",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Username atau password salah",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = create_access_token(
            data={"user_id": user.id, "role": user.role.value}
        )

        return {"access_token": token, "token_type": "bearer"}
