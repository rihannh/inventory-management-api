"""
ORM model for the requests table.

Defines the Request model and RequestStatus enum used throughout the application.
"""

import enum

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.base import TimestampMixin


class RequestStatus(str, enum.Enum):
    """Lifecycle statuses for an item request."""

    REQUESTED = "REQUESTED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


class Request(Base, TimestampMixin):
    """SQLAlchemy ORM model representing an item request."""

    __tablename__ = "requests"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_requests_quantity_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("items.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_item_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, name="requeststatus"),
        nullable=False,
        default=RequestStatus.REQUESTED,
    )
    pin_code: Mapped[str | None] = mapped_column(String(4), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship(  # noqa: F821
        "User",
        lazy="select",
    )
    item: Mapped["Item"] = relationship(  # noqa: F821
        "Item",
        lazy="select",
    )
