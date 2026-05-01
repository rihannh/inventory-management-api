"""
Stock movement router.

Provides endpoints for recording stock-in movements and retrieving
stock movement history. All endpoints are restricted to PENGADAAN role.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.user import User, UserRole
from app.schemas.stock_movement import StockInCreate, StockMovementResponse
from app.services.stock_service import StockService

router = APIRouter(prefix="/stock-movements", tags=["Stock Movements"])

_stock_service = StockService()


@router.post(
    "/in",
    response_model=StockMovementResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_stock_in(
    body: StockInCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> StockMovementResponse:
    """Record a stock-in movement.

    Adds the given quantity to the item's physical stock and creates
    a StockMovement record of type IN.

    Args:
        body: Stock-in creation payload (item_id, quantity, receipt_url).
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        The newly created stock movement record.

    Raises:
        HTTPException 404: If the item is not found.
        HTTPException 422: If quantity <= 0 or receipt_url is empty.
    """
    return _stock_service.add_stock_in(db, body, current_user)


@router.get(
    "",
    response_model=list[StockMovementResponse],
    status_code=status.HTTP_200_OK,
)
def get_all_movements(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> list[StockMovementResponse]:
    """Retrieve all stock movement records.

    Args:
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        List of all stock movement records.
    """
    return _stock_service.get_all_movements(db)
