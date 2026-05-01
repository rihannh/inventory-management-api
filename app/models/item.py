"""
ORM model for the items table.

Defines the Item model representing physical inventory items.
"""

from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base
from app.models.base import TimestampMixin


class Item(Base, TimestampMixin):
    """SQLAlchemy ORM model representing an inventory item."""

    __tablename__ = "items"

    __table_args__ = (
        CheckConstraint("stock >= 0", name="ck_items_stock_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    unit: Mapped[str] = mapped_column(String(50), nullable=False)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
