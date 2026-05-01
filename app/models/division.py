"""
ORM model for the divisions table.
"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.base import TimestampMixin


class Division(Base, TimestampMixin):
    """SQLAlchemy ORM model representing an organisational division."""

    __tablename__ = "divisions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    # Relationships
    users: Mapped[list["User"]] = relationship(  # noqa: F821
        "User",
        back_populates="division",
        lazy="select",
    )
