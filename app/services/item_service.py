"""
Service layer for item management.

Provides CRUD operations for inventory items with:
- stok_tersedia calculation on-the-fly (stock - approved_qty)
- Audit logging for every mutating operation (within the same transaction)
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.item import Item
from app.models.user import User
from app.repositories.item_repository import ItemRepository
from app.repositories.request_repository import RequestRepository
from app.schemas.item import ItemCreate, ItemUpdate
from app.services.audit_service import AuditService


class ItemService:
    """Handles item management business logic."""

    def __init__(self) -> None:
        self._item_repo = ItemRepository()
        self._request_repo = RequestRepository()
        self._audit_service = AuditService()

    # ------------------------------------------------------------------
    # Basic CRUD
    # ------------------------------------------------------------------

    def create_item(self, db: Session, data: ItemCreate, current_user: User) -> Item:
        """Create a new inventory item.

        Steps:
        1. Create an Item ORM object from the provided data.
        2. Persist it via the repository.
        3. Log the creation action via AuditService (same transaction).
        4. Commit and refresh, then return the created item.

        Args:
            db: Active SQLAlchemy session.
            data: Validated ItemCreate payload.
            current_user: The authenticated user performing the action.

        Returns:
            The newly created Item instance.
        """
        item = Item(
            name=data.name,
            unit=data.unit,
            stock=data.stock,
        )

        self._item_repo.create(db, item)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="ITEM_CREATED",
            description=f"Item '{data.name}' created with stock {data.stock} {data.unit}",
        )

        db.commit()
        db.refresh(item)
        return item

    def get_item(self, db: Session, item_id: int) -> Item:
        """Retrieve a single item by ID.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to retrieve.

        Returns:
            The Item instance.

        Raises:
            HTTPException 404: If no item with the given ID exists.
        """
        item = self._item_repo.get_by_id(db, item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )
        return item

    def get_all_items(self, db: Session) -> list[Item]:
        """Return all items in the system.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of all Item instances.
        """
        return self._item_repo.get_all(db)

    def update_item(
        self,
        db: Session,
        item_id: int,
        data: ItemUpdate,
        current_user: User,
    ) -> Item:
        """Update an existing item's data.

        Steps:
        1. Verify the item exists → raise HTTP 404 if not found.
        2. Apply the updates via the repository.
        3. Log the update action via AuditService (same transaction).
        4. Commit and refresh, then return the updated item.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to update.
            data: Validated ItemUpdate payload (all fields optional).
            current_user: The authenticated user performing the action.

        Returns:
            The updated Item instance.

        Raises:
            HTTPException 404: If the item is not found.
        """
        item = self._item_repo.get_by_id(db, item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )

        fields: dict = data.model_dump(exclude_none=True)
        item = self._item_repo.update(db, item_id, fields)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="ITEM_UPDATED",
            description=f"Item {item_id} updated",
        )

        db.commit()
        db.refresh(item)
        return item

    def delete_item(self, db: Session, item_id: int, current_user: User) -> bool:
        """Delete an item from the system.

        Steps:
        1. Verify the item exists → raise HTTP 404 if not found.
        2. Delete the item via the repository.
        3. Log the deletion action via AuditService (same transaction).
        4. Commit and return True.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to delete.
            current_user: The authenticated user performing the action.

        Returns:
            True if the item was successfully deleted.

        Raises:
            HTTPException 404: If the item is not found.
        """
        item = self._item_repo.get_by_id(db, item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )

        self._item_repo.delete(db, item_id)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="ITEM_DELETED",
            description=f"Item {item_id} deleted",
        )

        db.commit()
        return True

    def update_stock(
        self,
        db: Session,
        item_id: int,
        new_stock: int,
        current_user: User,
    ) -> Item:
        """Correct the physical stock of an item to a specific value.

        Steps:
        1. Verify the item exists → raise HTTP 404 if not found.
        2. Validate new_stock >= 0 → raise HTTP 422 if negative.
        3. Update the stock via the repository.
        4. Log the stock update via AuditService (same transaction).
        5. Commit and refresh, then return the updated item.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to update.
            new_stock: The new stock value (must be >= 0).
            current_user: The authenticated user performing the action.

        Returns:
            The updated Item instance.

        Raises:
            HTTPException 404: If the item is not found.
            HTTPException 422: If new_stock is negative.
        """
        item = self._item_repo.get_by_id(db, item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )

        if new_stock < 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Stock value cannot be negative",
            )

        item = self._item_repo.update_stock(db, item_id, new_stock)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="STOCK_UPDATED",
            description=f"Stock for item {item_id} updated to {new_stock}",
        )

        db.commit()
        db.refresh(item)
        return item

    # ------------------------------------------------------------------
    # stok_tersedia calculations
    # ------------------------------------------------------------------

    def get_item_with_available_stock(self, db: Session, item_id: int) -> dict:
        """Retrieve an item with its calculated stok_tersedia.

        stok_tersedia = max(0, stock - total_approved_qty)

        where total_approved_qty is the sum of quantities across all
        APPROVED (but not yet COMPLETED) requests for this item.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to retrieve.

        Returns:
            Dict containing all item fields plus ``stok_tersedia``.

        Raises:
            HTTPException 404: If no item with the given ID exists.
        """
        item = self._item_repo.get_by_id(db, item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )

        approved_qty = self._request_repo.get_approved_quantity_by_item(db, item_id)
        stok_tersedia = max(0, item.stock - approved_qty)

        # Build a plain dict from the ORM instance, excluding SQLAlchemy internals
        item_dict = {
            col.name: getattr(item, col.name)
            for col in item.__table__.columns
        }
        item_dict["stok_tersedia"] = stok_tersedia
        return item_dict

    def get_all_items_with_available_stock(self, db: Session) -> list[dict]:
        """Retrieve all items with their calculated stok_tersedia.

        For each item, stok_tersedia = max(0, stock - total_approved_qty).

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of dicts, each containing all item fields plus ``stok_tersedia``.
        """
        items = self._item_repo.get_all(db)
        result = []
        for item in items:
            approved_qty = self._request_repo.get_approved_quantity_by_item(db, item.id)
            stok_tersedia = max(0, item.stock - approved_qty)

            item_dict = {
                col.name: getattr(item, col.name)
                for col in item.__table__.columns
            }
            item_dict["stok_tersedia"] = stok_tersedia
            result.append(item_dict)

        return result
