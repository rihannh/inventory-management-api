"""
FastAPI dependency injection for authentication and RBAC.

Provides:
- get_db()           — yield a database session per request
- get_current_user() — validate JWT and return the authenticated User object
- require_role()     — factory that returns a role-checking dependency
"""

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.database import get_db
from app.models.user import User, UserRole

# OAuth2 scheme — points to the login endpoint so Swagger UI can authenticate
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate the Bearer JWT token and return the corresponding User.

    Args:
        token: The raw JWT string extracted from the Authorization header.
        db:    An active database session (injected by get_db).

    Returns:
        The authenticated and active User object.

    Raises:
        HTTPException 401: If the token is missing, expired, or invalid
                           (raised by decode_access_token).
        HTTPException 401: If the user referenced in the token does not exist
                           or has been deactivated.
    """
    payload = decode_access_token(token)  # raises 401 if invalid/expired

    user_id: int | None = payload.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: missing user_id claim",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user: User | None = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_role(*roles: UserRole) -> Callable[..., User]:
    """Factory that returns a FastAPI dependency enforcing role-based access.

    Usage::

        @router.get("/admin-only")
        def admin_endpoint(
            current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL))
        ):
            ...

        @router.get("/items")
        def list_items(
            current_user: User = Depends(
                require_role(UserRole.PENGADAAN, UserRole.RUANGAN)
            )
        ):
            ...

    Args:
        *roles: One or more UserRole values that are permitted to access the
                endpoint.

    Returns:
        A FastAPI-compatible dependency callable that resolves to the
        authenticated User if their role is in *roles*, or raises HTTP 403.
    """

    def role_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:
        """Check that the authenticated user holds one of the required roles.

        Args:
            current_user: The authenticated user (injected by get_current_user).

        Returns:
            The authenticated user if their role is permitted.

        Raises:
            HTTPException 403: If the user's role is not in the allowed roles.
        """
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: insufficient role",
            )
        return current_user

    return role_checker
