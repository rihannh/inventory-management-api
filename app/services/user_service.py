"""
Service layer for user management.

Provides CRUD operations for user accounts with:
- Password hashing before storage
- Audit logging for every mutating operation (within the same transaction)
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from app.services.audit_service import AuditService


class UserService:
    """Handles user management business logic."""

    def __init__(self) -> None:
        self._user_repo = UserRepository()
        self._audit_service = AuditService()

    def create_user(self, db: Session, data: UserCreate, current_user: User) -> User:
        """Create a new user account.

        Steps:
        1. Check if username already exists → raise HTTP 409 if taken.
        2. Hash the plaintext password.
        3. Create a User ORM object and persist it via the repository.
        4. Log the creation action via AuditService (same transaction).
        5. Commit and refresh, then return the created user.

        Args:
            db: Active SQLAlchemy session.
            data: Validated UserCreate payload.
            current_user: The authenticated user performing the action.

        Returns:
            The newly created User instance.

        Raises:
            HTTPException 409: If the username is already taken.
        """
        existing = self._user_repo.get_by_username(db, data.username)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already exists",
            )

        user = User(
            name=data.name,
            username=data.username,
            password_hash=hash_password(data.password),
            role=data.role,
            division_id=data.division_id,
        )

        self._user_repo.create(db, user)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="USER_CREATED",
            description=f"User {data.username} created",
        )

        db.commit()
        db.refresh(user)
        return user

    def get_user(self, db: Session, user_id: int) -> User:
        """Retrieve a single user by ID.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user to retrieve.

        Returns:
            The User instance.

        Raises:
            HTTPException 404: If no user with the given ID exists.
        """
        user = self._user_repo.get_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        return user

    def get_all_users(self, db: Session) -> list[User]:
        """Return all users in the system.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of all User instances.
        """
        return self._user_repo.get_all(db)

    def update_user(
        self,
        db: Session,
        user_id: int,
        data: UserUpdate,
        current_user: User,
    ) -> User:
        """Update an existing user's data.

        Steps:
        1. Verify the user exists → raise HTTP 404 if not found.
        2. If a new username is provided and differs from the current one,
           check uniqueness → raise HTTP 409 if taken.
        3. If a new password is provided, hash it before storing.
        4. Apply the updates via the repository.
        5. Log the update action via AuditService (same transaction).
        6. Commit and refresh, then return the updated user.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user to update.
            data: Validated UserUpdate payload (all fields optional).
            current_user: The authenticated user performing the action.

        Returns:
            The updated User instance.

        Raises:
            HTTPException 404: If the user is not found.
            HTTPException 409: If the new username is already taken.
        """
        user = self._user_repo.get_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        fields: dict = data.model_dump(exclude_none=True)

        # Handle username uniqueness check
        if "username" in fields and fields["username"] != user.username:
            existing = self._user_repo.get_by_username(db, fields["username"])
            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Username already exists",
                )

        # Hash password if provided
        if "password" in fields:
            fields["password_hash"] = hash_password(fields.pop("password"))

        user = self._user_repo.update(db, user_id, fields)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="USER_UPDATED",
            description=f"User {user_id} updated",
        )

        db.commit()
        db.refresh(user)
        return user

    def delete_user(self, db: Session, user_id: int, current_user: User) -> bool:
        """Delete a user from the system.

        Steps:
        1. Verify the user exists → raise HTTP 404 if not found.
        2. Delete the user via the repository.
        3. Log the deletion action via AuditService (same transaction).
        4. Commit and return True.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user to delete.
            current_user: The authenticated user performing the action.

        Returns:
            True if the user was successfully deleted.

        Raises:
            HTTPException 404: If the user is not found.
        """
        user = self._user_repo.get_by_id(db, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        self._user_repo.delete(db, user_id)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="USER_DELETED",
            description=f"User {user_id} deleted",
        )

        db.commit()
        return True
