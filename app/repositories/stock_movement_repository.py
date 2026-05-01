"""
Repository for StockMovement database operations.

All methods accept an active SQLAlchemy Session and do NOT commit — committing
is the responsibility of the calling service layer.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.stock_movement import MovementType, StockMovement


class StockMovementRepository:
    """Encapsulates all database access for the StockMovement model."""

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_all(self, db: Session) -> list[StockMovement]:
        """Return all stock movements in the database.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of StockMovement instances (may be empty).
        """
        return db.query(StockMovement).all()

    def get_by_type(self, db: Session, movement_type: MovementType) -> list[StockMovement]:
        """Return all stock movements of the given type.

        Args:
            db: Active SQLAlchemy session.
            movement_type: MovementType.IN or MovementType.OUT.

        Returns:
            List of StockMovement instances matching the given type.
        """
        return (
            db.query(StockMovement)
            .filter(StockMovement.type == movement_type)
            .all()
        )

    def get_by_date_range(
        self,
        db: Session,
        start_date: datetime,
        end_date: datetime,
        movement_type: MovementType | None = None,
    ) -> list[StockMovement]:
        """Return stock movements within the given date range, optionally filtered by type.

        Args:
            db: Active SQLAlchemy session.
            start_date: Inclusive lower bound for ``created_at``.
            end_date: Inclusive upper bound for ``created_at``.
            movement_type: Optional MovementType to further filter results.

        Returns:
            List of StockMovement instances within the date range.
        """
        query = db.query(StockMovement).filter(
            StockMovement.created_at >= start_date,
            StockMovement.created_at <= end_date,
        )

        if movement_type is not None:
            query = query.filter(StockMovement.type == movement_type)

        return query.all()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(self, db: Session, movement: StockMovement) -> StockMovement:
        """Add a new StockMovement to the session.

        The caller is responsible for calling ``db.commit()`` and
        ``db.refresh(movement)`` after this method returns.

        Args:
            db: Active SQLAlchemy session.
            movement: Fully-populated StockMovement ORM instance to persist.

        Returns:
            The same StockMovement instance (not yet committed).
        """
        db.add(movement)
        return movement
