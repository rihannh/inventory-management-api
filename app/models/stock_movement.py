"""
ORM model for the stock_movements table.

Defines the StockMovement model and MovementType enum used throughout the application.
"""

import enum
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class MovementType(str, enum.Enum):
    """Direction of a stock movement."""

    IN = "IN"
    OUT = "OUT"


class StockMovement(Base):
    """SQLAlchemy ORM model representing a stock movement event."""

    __tablename__ = "stock_movements"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_stock_movements_quantity_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("items.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    request_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    type: Mapped[MovementType] = mapped_column(
        Enum(MovementType, name="movementtype"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    receipt_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    item: Mapped["Item"] = relationship(  # noqa: F821
        "Item",
        lazy="select",
    )
    user: Mapped["User"] = relationship(  # noqa: F821
        "User",
        lazy="select",
    )
    request: Mapped["Request"] = relationship(  # noqa: F821
        "Request",
        lazy="select",
    )
