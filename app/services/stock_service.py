"""
Service layer for stock management.

Provides operations for recording stock-in movements and retrieving
stock movement history.
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.stock_movement import MovementType, StockMovement
from app.models.user import User
from app.repositories.item_repository import ItemRepository
from app.repositories.stock_movement_repository import StockMovementRepository
from app.schemas.stock_movement import StockInCreate
from app.services.audit_service import AuditService


class StockService:
    """Handles stock management business logic."""

    def __init__(self) -> None:
        self._item_repo = ItemRepository()
        self._stock_movement_repo = StockMovementRepository()
        self._audit_service = AuditService()

    def add_stock_in(
        self,
        db: Session,
        data: StockInCreate,
        current_user: User,
    ) -> StockMovement:
        """Record a stock-in movement and update the item's physical stock.

        Steps:
        1. Retrieve the item by item_id → raise HTTP 404 if not found.
        2. Add data.quantity to item.stock.
        3. Create a StockMovement record with type IN.
        4. Persist the movement via the repository.
        5. Log the action via AuditService (same transaction).
        6. Commit and refresh, then return the movement.

        Args:
            db: Active SQLAlchemy session.
            data: Validated StockInCreate payload.
            current_user: The authenticated user performing the action.

        Returns:
            The newly created StockMovement instance.

        Raises:
            HTTPException 404: If the item is not found.
        """
        item = self._item_repo.get_by_id(db, data.item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )

        item.stock += data.quantity

        movement = StockMovement(
            item_id=data.item_id,
            user_id=current_user.id,
            request_id=None,
            type=MovementType.IN,
            quantity=data.quantity,
            receipt_url=data.receipt_url,
        )

        self._stock_movement_repo.create(db, movement)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="STOCK_IN",
            description=(
                f"Stok masuk {data.quantity} untuk item {item.name}, "
                f"receipt: {data.receipt_url}"
            ),
        )

        db.commit()
        db.refresh(movement)
        return movement

    def get_all_movements(self, db: Session) -> list[StockMovement]:
        """Return all stock movement records.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of all StockMovement instances.
        """
        return self._stock_movement_repo.get_all(db)
