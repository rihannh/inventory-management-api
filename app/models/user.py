"""
ORM model for the users table.

Defines the User model and UserRole enum used throughout the application.
"""

import enum

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.base import TimestampMixin


class UserRole(str, enum.Enum):
    """Roles available in the system."""

    ADMIN_CENTRAL = "admin_central"
    PENGADAAN = "pengadaan"
    RUANGAN = "ruangan"


class User(Base, TimestampMixin):
    """SQLAlchemy ORM model representing a system user."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="userrole"),
        nullable=False,
    )
    division_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("divisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    division: Mapped["Division"] = relationship(  # noqa: F821
        "Division",
        back_populates="users",
        lazy="select",
    )
