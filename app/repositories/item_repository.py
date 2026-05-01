"""
Repository for Item database operations.

All methods accept an active SQLAlchemy Session and do NOT commit — committing
is the responsibility of the calling service layer.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.models.item import Item


class ItemRepository:
    """Encapsulates all database access for the Item model."""

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_by_id(self, db: Session, item_id: int) -> Item | None:
        """Return the Item with the given primary key, or None if not found.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to retrieve.

        Returns:
            Item instance or None.
        """
        return db.query(Item).filter(Item.id == item_id).first()

    def get_all(self, db: Session) -> list[Item]:
        """Return all items in the database.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of Item instances (may be empty).
        """
        return db.query(Item).all()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(self, db: Session, item: Item) -> Item:
        """Add a new Item to the session.

        The caller is responsible for calling ``db.commit()`` and
        ``db.refresh(item)`` after this method returns.

        Args:
            db: Active SQLAlchemy session.
            item: Fully-populated Item ORM instance to persist.

        Returns:
            The same Item instance (not yet committed).
        """
        db.add(item)
        return item

    def update(self, db: Session, item_id: int, fields: dict[str, Any]) -> Item | None:
        """Update fields on an existing Item.

        Only the keys present in *fields* are updated; all other columns are
        left unchanged.  The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to update.
            fields: Mapping of column names to new values.

        Returns:
            Updated Item instance, or None if the item was not found.
        """
        item = self.get_by_id(db, item_id)
        if item is None:
            return None

        for key, value in fields.items():
            setattr(item, key, value)

        return item

    def delete(self, db: Session, item_id: int) -> bool:
        """Permanently delete an Item from the database (hard delete).

        The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to delete.

        Returns:
            True if the item was found and deleted, False if not found.
        """
        item = self.get_by_id(db, item_id)
        if item is None:
            return False

        db.delete(item)
        return True

    def update_stock(self, db: Session, item_id: int, new_stock: int) -> Item | None:
        """Set the stock of an Item to a specific value (stock correction).

        The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to update.
            new_stock: The new stock value to set (must be >= 0).

        Returns:
            Updated Item instance, or None if the item was not found.
        """
        item = self.get_by_id(db, item_id)
        if item is None:
            return None

        item.stock = new_stock
        return item
