"""
Service layer for division management.

Provides CRUD operations for organisational divisions with:
- Name uniqueness enforcement
- Audit logging for every mutating operation (within the same transaction)
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.division import Division
from app.models.user import User
from app.repositories.division_repository import DivisionRepository
from app.schemas.division import DivisionCreate, DivisionUpdate
from app.services.audit_service import AuditService


class DivisionService:
    """Handles division management business logic."""

    def __init__(self) -> None:
        self._division_repo = DivisionRepository()
        self._audit_service = AuditService()

    def create_division(
        self, db: Session, data: DivisionCreate, current_user: User
    ) -> Division:
        """Create a new division.

        Steps:
        1. Check if division name already exists → raise HTTP 409 if taken.
        2. Create a Division ORM object and persist it via the repository.
        3. Log the creation action via AuditService (same transaction).
        4. Commit and refresh, then return the created division.

        Args:
            db: Active SQLAlchemy session.
            data: Validated DivisionCreate payload.
            current_user: The authenticated user performing the action.

        Returns:
            The newly created Division instance.

        Raises:
            HTTPException 409: If the division name is already taken.
        """
        existing = db.query(Division).filter(Division.name == data.name).first()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Division name already exists",
            )

        division = Division(name=data.name)

        self._division_repo.create(db, division)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="DIVISION_CREATED",
            description=f"Division '{data.name}' created",
        )

        db.commit()
        db.refresh(division)
        return division

    def get_division(self, db: Session, division_id: int) -> Division:
        """Retrieve a single division by ID.

        Args:
            db: Active SQLAlchemy session.
            division_id: Primary key of the division to retrieve.

        Returns:
            The Division instance.

        Raises:
            HTTPException 404: If no division with the given ID exists.
        """
        division = self._division_repo.get_by_id(db, division_id)
        if division is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Division not found",
            )
        return division

    def get_all_divisions(self, db: Session) -> list[Division]:
        """Return all divisions in the system.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of all Division instances.
        """
        return self._division_repo.get_all(db)

    def update_division(
        self,
        db: Session,
        division_id: int,
        data: DivisionUpdate,
        current_user: User,
    ) -> Division:
        """Update an existing division's data.

        Steps:
        1. Verify the division exists → raise HTTP 404 if not found.
        2. If a new name is provided, check uniqueness against other divisions
           → raise HTTP 409 if taken by another division.
        3. Apply the updates via the repository.
        4. Log the update action via AuditService (same transaction).
        5. Commit and refresh, then return the updated division.

        Args:
            db: Active SQLAlchemy session.
            division_id: Primary key of the division to update.
            data: Validated DivisionUpdate payload (all fields optional).
            current_user: The authenticated user performing the action.

        Returns:
            The updated Division instance.

        Raises:
            HTTPException 404: If the division is not found.
            HTTPException 409: If the new name is already taken by another division.
        """
        division = self._division_repo.get_by_id(db, division_id)
        if division is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Division not found",
            )

        fields: dict = data.model_dump(exclude_none=True)

        # Handle name uniqueness check — only if name differs from current
        if "name" in fields and fields["name"] != division.name:
            existing = db.query(Division).filter(Division.name == fields["name"]).first()
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Division name already exists",
                )

        division = self._division_repo.update(db, division_id, fields)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="DIVISION_UPDATED",
            description=f"Division {division_id} updated",
        )

        db.commit()
        db.refresh(division)
        return division

    def delete_division(
        self, db: Session, division_id: int, current_user: User
    ) -> bool:
        """Delete a division from the system.

        Steps:
        1. Verify the division exists → raise HTTP 404 if not found.
        2. Delete the division via the repository.
        3. Log the deletion action via AuditService (same transaction).
        4. Commit and return True.

        Args:
            db: Active SQLAlchemy session.
            division_id: Primary key of the division to delete.
            current_user: The authenticated user performing the action.

        Returns:
            True if the division was successfully deleted.

        Raises:
            HTTPException 404: If the division is not found.
        """
        division = self._division_repo.get_by_id(db, division_id)
        if division is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Division not found",
            )

        self._division_repo.delete(db, division_id)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="DIVISION_DELETED",
            description=f"Division {division_id} deleted",
        )

        db.commit()
        return True
