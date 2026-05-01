"""
Repository for User database operations.

All methods accept an active SQLAlchemy Session and do NOT commit — committing
is the responsibility of the calling service layer.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Encapsulates all database access for the User model."""

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_by_id(self, db: Session, user_id: int) -> User | None:
        """Return the User with the given primary key, or None if not found.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user to retrieve.

        Returns:
            User instance or None.
        """
        return db.query(User).filter(User.id == user_id).first()

    def get_by_username(self, db: Session, username: str) -> User | None:
        """Return the User with the given username, or None if not found.

        Args:
            db: Active SQLAlchemy session.
            username: Unique username to look up.

        Returns:
            User instance or None.
        """
        return db.query(User).filter(User.username == username).first()

    def get_all(self, db: Session) -> list[User]:
        """Return all users in the database.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of User instances (may be empty).
        """
        return db.query(User).all()

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(self, db: Session, user: User) -> User:
        """Add a new User to the session.

        The caller is responsible for calling ``db.commit()`` and
        ``db.refresh(user)`` after this method returns.

        Args:
            db: Active SQLAlchemy session.
            user: Fully-populated User ORM instance to persist.

        Returns:
            The same User instance (not yet committed).
        """
        db.add(user)
        return user

    def update(self, db: Session, user_id: int, fields: dict[str, Any]) -> User | None:
        """Update fields on an existing User.

        Only the keys present in *fields* are updated; all other columns are
        left unchanged.  The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user to update.
            fields: Mapping of column names to new values.

        Returns:
            Updated User instance, or None if the user was not found.
        """
        user = self.get_by_id(db, user_id)
        if user is None:
            return None

        for key, value in fields.items():
            setattr(user, key, value)

        return user

    def delete(self, db: Session, user_id: int) -> bool:
        """Permanently delete a User from the database (hard delete).

        The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user to delete.

        Returns:
            True if the user was found and deleted, False if not found.
        """
        user = self.get_by_id(db, user_id)
        if user is None:
            return False

        db.delete(user)
        return True
