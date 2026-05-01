"""
Repository for Request database operations.

All methods accept an active SQLAlchemy Session and do NOT commit — committing
is the responsibility of the calling service layer.
"""

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.request import Request, RequestStatus


class RequestRepository:
    """Encapsulates all database access for the Request model."""

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_by_id(self, db: Session, request_id: int) -> Request | None:
        """Return the Request with the given primary key, or None if not found.

        Args:
            db: Active SQLAlchemy session.
            request_id: Primary key of the request to retrieve.

        Returns:
            Request instance or None.
        """
        return db.query(Request).filter(Request.id == request_id).first()

    def get_all(self, db: Session) -> list[Request]:
        """Return all requests in the database.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of Request instances (may be empty).
        """
        return db.query(Request).all()

    def get_by_user_id(self, db: Session, user_id: int) -> list[Request]:
        """Return all requests belonging to a specific user.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user whose requests to retrieve.

        Returns:
            List of Request instances for the given user (may be empty).
        """
        return db.query(Request).filter(Request.user_id == user_id).all()

    def get_approved_quantity_by_item(self, db: Session, item_id: int) -> int:
        """Return the total quantity of APPROVED requests for a given item.

        Used to calculate ``stok_tersedia``:
            stok_tersedia = stok_fisik - get_approved_quantity_by_item(db, item_id)

        Args:
            db: Active SQLAlchemy session.
            item_id: Primary key of the item to aggregate.

        Returns:
            Sum of ``quantity`` across all APPROVED requests for the item,
            or 0 if there are no such requests.
        """
        result: int = (
            db.query(func.coalesce(func.sum(Request.quantity), 0))
            .filter(
                Request.item_id == item_id,
                Request.status == RequestStatus.APPROVED,
            )
            .scalar()
        )
        return result

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(self, db: Session, request: Request) -> Request:
        """Add a new Request to the session.

        The caller is responsible for calling ``db.commit()`` and
        ``db.refresh(request)`` after this method returns.

        Args:
            db: Active SQLAlchemy session.
            request: Fully-populated Request ORM instance to persist.

        Returns:
            The same Request instance (not yet committed).
        """
        db.add(request)
        return request

    def update_status(
        self,
        db: Session,
        request_id: int,
        new_status: RequestStatus,
        pin_code: str | None = None,
    ) -> Request | None:
        """Update the status (and optionally the pin_code) of an existing Request.

        The caller is responsible for committing.

        Args:
            db: Active SQLAlchemy session.
            request_id: Primary key of the request to update.
            new_status: The new ``RequestStatus`` value to set.
            pin_code: Optional 4-digit PIN to store alongside the status change
                (typically set when transitioning to APPROVED).

        Returns:
            Updated Request instance, or None if the request was not found.
        """
        request = self.get_by_id(db, request_id)
        if request is None:
            return None

        request.status = new_status
        if pin_code is not None:
            request.pin_code = pin_code

        return request
