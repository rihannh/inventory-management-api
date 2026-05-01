"""
Repository for Division database operations.

All methods accept an active SQLAlchemy Session and do NOT commit — committing
is the responsibility of the calling service layer.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.models.division import Division


class DivisionRepository:
    """Encapsulates all database access for the Division model."""

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_by_id(self, db: Session, division_id: int) -> Division | None:
        """Return the Division with the given primary key, or None if not found.

        Args:
            db: Active SQLAlchemy session.
            division_id: Primary key of the division to retrieve.

        Returns:
            Division instance or None.
        """
        return db.query(Division).filter(Division.id == division_id).first()

    def get_all(self, db: Session) -> list[Division]:
        """Return all divisions in the database.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of Division instances (may be empty).
        """
        return db.query(Division).all()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(self, db: Session, division: Division) -> Division:
        """Add a new Division to the session.

        The caller is responsible for calling ``db.commit()`` and
        ``db.refresh(division)`` after this method returns.

        Args:
            db: Active SQLAlchemy session.
            division: Fully-populated Division ORM instance to persist.

        Returns:
            The same Division instance (not yet committed).
        """
        db.add(division)
        return division

    def update(self, db: Session, division_id: int, fields: dict[str, Any]) -> Division | None:
        """Update fields on an existing Division.

        Only the keys present in *fields* are updated; all other columns are
        left unchanged.  The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            division_id: Primary key of the division to update.
            fields: Mapping of column names to new values.

        Returns:
            Updated Division instance, or None if the division was not found.
        """
        division = self.get_by_id(db, division_id)
        if division is None:
            return None

        for key, value in fields.items():
            setattr(division, key, value)

        return division

    def delete(self, db: Session, division_id: int) -> bool:
        """Permanently delete a Division from the database (hard delete).

        The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            division_id: Primary key of the division to delete.

        Returns:
            True if the division was found and deleted, False if not found.
        """
        division = self.get_by_id(db, division_id)
        if division is None:
            return False

        db.delete(division)
        return True
