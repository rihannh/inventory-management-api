"""
User management router.

Provides CRUD endpoints for managing user accounts.
All endpoints are restricted to ADMIN_CENTRAL role.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])

_user_service = UserService()


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> UserResponse:
    """Create a new user account.

    Args:
        body: User creation payload.
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        The newly created user.

    Raises:
        HTTPException 409: If the username is already taken.
    """
    return _user_service.create_user(db, body, current_user)


@router.get("", response_model=list[UserResponse], status_code=status.HTTP_200_OK)
def get_all_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> list[UserResponse]:
    """Retrieve all users in the system.

    Args:
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        List of all users.
    """
    return _user_service.get_all_users(db)


@router.get("/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> UserResponse:
    """Retrieve a single user by ID.

    Args:
        user_id: Primary key of the user to retrieve.
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        The requested user.

    Raises:
        HTTPException 404: If no user with the given ID exists.
    """
    return _user_service.get_user(db, user_id)


@router.put("/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK)
def update_user(
    user_id: int,
    body: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> UserResponse:
    """Update an existing user's data.

    Args:
        user_id: Primary key of the user to update.
        body: User update payload (all fields optional).
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        The updated user.

    Raises:
        HTTPException 404: If the user is not found.
        HTTPException 409: If the new username is already taken.
    """
    return _user_service.update_user(db, user_id, body, current_user)


@router.delete("/{user_id}", status_code=status.HTTP_200_OK)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> dict:
    """Delete a user from the system.

    Args:
        user_id: Primary key of the user to delete.
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        Confirmation message.

    Raises:
        HTTPException 404: If the user is not found.
    """
    _user_service.delete_user(db, user_id, current_user)
    return {"message": "User deleted successfully"}
