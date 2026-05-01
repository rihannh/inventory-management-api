"""
Division management router.

Provides CRUD endpoints for managing organisational divisions.
All endpoints are restricted to ADMIN_CENTRAL role.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.user import User, UserRole
from app.schemas.division import DivisionCreate, DivisionResponse, DivisionUpdate
from app.services.division_service import DivisionService

router = APIRouter(prefix="/divisions", tags=["Divisions"])

_division_service = DivisionService()


@router.post("", response_model=DivisionResponse, status_code=status.HTTP_201_CREATED)
def create_division(
    body: DivisionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> DivisionResponse:
    """Create a new division.

    Args:
        body: Division creation payload.
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        The newly created division.

    Raises:
        HTTPException 409: If the division name is already taken.
    """
    return _division_service.create_division(db, body, current_user)


@router.get("", response_model=list[DivisionResponse], status_code=status.HTTP_200_OK)
def get_all_divisions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> list[DivisionResponse]:
    """Retrieve all divisions in the system.

    Args:
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        List of all divisions.
    """
    return _division_service.get_all_divisions(db)


@router.put(
    "/{division_id}", response_model=DivisionResponse, status_code=status.HTTP_200_OK
)
def update_division(
    division_id: int,
    body: DivisionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> DivisionResponse:
    """Update an existing division's data.

    Args:
        division_id: Primary key of the division to update.
        body: Division update payload (all fields optional).
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        The updated division.

    Raises:
        HTTPException 404: If the division is not found.
        HTTPException 409: If the new name is already taken by another division.
    """
    return _division_service.update_division(db, division_id, body, current_user)


@router.delete("/{division_id}", status_code=status.HTTP_200_OK)
def delete_division(
    division_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> dict:
    """Delete a division from the system.

    Args:
        division_id: Primary key of the division to delete.
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        Confirmation message.

    Raises:
        HTTPException 404: If the division is not found.
    """
    _division_service.delete_division(db, division_id, current_user)
    return {"message": "Division deleted successfully"}
