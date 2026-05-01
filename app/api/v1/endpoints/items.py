"""
Item management router.

Provides CRUD endpoints for managing inventory items, including
stock correction and stok_tersedia calculation on GET responses.

Role access:
- PENGADAAN: full access (create, read, update, delete, stock correction)
- RUANGAN: read-only access (GET endpoints)
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.user import User, UserRole
from app.schemas.item import ItemCreate, ItemResponse, ItemUpdate, StockUpdateRequest
from app.services.item_service import ItemService

router = APIRouter(prefix="/items", tags=["Items"])

_item_service = ItemService()


@router.post("", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
def create_item(
    body: ItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> ItemResponse:
    """Create a new inventory item.

    Args:
        body: Item creation payload (name, unit, stock).
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        The newly created item including stok_tersedia field.
    """
    item = _item_service.create_item(db, body, current_user)
    return _item_service.get_item_with_available_stock(db, item.id)


@router.get("", response_model=list[ItemResponse], status_code=status.HTTP_200_OK)
def get_all_items(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN, UserRole.RUANGAN)),
) -> list[ItemResponse]:
    """Retrieve all inventory items with stok_tersedia.

    stok_tersedia is calculated as max(0, stock - total_approved_qty).

    Args:
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN or RUANGAN user.

    Returns:
        List of all items including stok_tersedia field.
    """
    return _item_service.get_all_items_with_available_stock(db)


@router.get("/{item_id}", response_model=ItemResponse, status_code=status.HTTP_200_OK)
def get_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN, UserRole.RUANGAN)),
) -> ItemResponse:
    """Retrieve a single inventory item by ID with stok_tersedia.

    Args:
        item_id: Primary key of the item to retrieve.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN or RUANGAN user.

    Returns:
        The requested item including stok_tersedia field.

    Raises:
        HTTPException 404: If no item with the given ID exists.
    """
    return _item_service.get_item_with_available_stock(db, item_id)


@router.put("/{item_id}", response_model=ItemResponse, status_code=status.HTTP_200_OK)
def update_item(
    item_id: int,
    body: ItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> ItemResponse:
    """Update an existing inventory item.

    Args:
        item_id: Primary key of the item to update.
        body: Item update payload (all fields optional).
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        The updated item including stok_tersedia field.

    Raises:
        HTTPException 404: If the item is not found.
    """
    _item_service.update_item(db, item_id, body, current_user)
    return _item_service.get_item_with_available_stock(db, item_id)


@router.delete("/{item_id}", status_code=status.HTTP_200_OK)
def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> dict:
    """Delete an inventory item from the system.

    Args:
        item_id: Primary key of the item to delete.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        Confirmation message.

    Raises:
        HTTPException 404: If the item is not found.
    """
    _item_service.delete_item(db, item_id, current_user)
    return {"message": "Item deleted successfully"}


@router.put(
    "/{item_id}/stock",
    response_model=ItemResponse,
    status_code=status.HTTP_200_OK,
)
def update_stock(
    item_id: int,
    body: StockUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> ItemResponse:
    """Correct the physical stock of an item to a specific value.

    Args:
        item_id: Primary key of the item to update.
        body: Stock update payload (stock >= 0).
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        The updated item with new stock value including stok_tersedia field.

    Raises:
        HTTPException 404: If the item is not found.
        HTTPException 422: If the stock value is negative.
    """
    _item_service.update_stock(db, item_id, body.stock, current_user)
    return _item_service.get_item_with_available_stock(db, item_id)
