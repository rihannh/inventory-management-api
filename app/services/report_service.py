"""
Service layer for reporting operations.

Provides methods to generate reports for stock movements (IN/OUT) and
item requests, with optional filtering by date range and status.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.request import Request, RequestStatus
from app.models.stock_movement import MovementType, StockMovement
from app.repositories.request_repository import RequestRepository
from app.repositories.stock_movement_repository import StockMovementRepository


class ReportService:
    """Handles report generation for stock movements and requests."""

    def __init__(
        self,
        stock_movement_repo: StockMovementRepository | None = None,
        request_repo: RequestRepository | None = None,
    ) -> None:
        self.stock_movement_repo = stock_movement_repo or StockMovementRepository()
        self.request_repo = request_repo or RequestRepository()

    def get_stock_in_report(
        self,
        db: Session,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[StockMovement]:
        """Return all stock-in movements, optionally filtered by date range.

        Args:
            db: Active SQLAlchemy session.
            start_date: Optional inclusive lower bound for ``created_at``.
            end_date: Optional inclusive upper bound for ``created_at``.

        Returns:
            List of StockMovement instances with type IN.
        """
        if start_date is not None and end_date is not None:
            return self.stock_movement_repo.get_by_date_range(
                db, start_date, end_date, MovementType.IN
            )
        return self.stock_movement_repo.get_by_type(db, MovementType.IN)

    def get_stock_out_report(
        self,
        db: Session,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[StockMovement]:
        """Return all stock-out movements, optionally filtered by date range.

        Args:
            db: Active SQLAlchemy session.
            start_date: Optional inclusive lower bound for ``created_at``.
            end_date: Optional inclusive upper bound for ``created_at``.

        Returns:
            List of StockMovement instances with type OUT.
        """
        if start_date is not None and end_date is not None:
            return self.stock_movement_repo.get_by_date_range(
                db, start_date, end_date, MovementType.OUT
            )
        return self.stock_movement_repo.get_by_type(db, MovementType.OUT)

    def get_requests_report(
        self,
        db: Session,
        status: Optional[RequestStatus] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> list[Request]:
        """Return all requests, optionally filtered by status and/or date range.

        Args:
            db: Active SQLAlchemy session.
            status: Optional RequestStatus to filter by.
            start_date: Optional inclusive lower bound for ``created_at``.
            end_date: Optional inclusive upper bound for ``created_at``.

        Returns:
            List of Request instances matching the given filters.
        """
        query = db.query(Request)

        if status is not None:
            query = query.filter(Request.status == status)

        if start_date is not None:
            query = query.filter(Request.created_at >= start_date)

        if end_date is not None:
            query = query.filter(Request.created_at <= end_date)

        return query.all()
