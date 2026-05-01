"""
Reports router.

Provides endpoints for generating inventory reports.
All endpoints are restricted to PENGADAAN role.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.request import RequestStatus
from app.models.user import User, UserRole
from app.schemas.report import RequestReportResponse, StockReportResponse
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])

_report_service = ReportService()


@router.get(
    "/stock-in",
    response_model=list[StockReportResponse],
    status_code=status.HTTP_200_OK,
)
def get_stock_in_report(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> list[StockReportResponse]:
    """Retrieve stock-in movement report with optional date range filter.

    Args:
        start_date: Optional inclusive lower bound for movement date.
        end_date: Optional inclusive upper bound for movement date.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        List of stock-in movements matching the given filters.
    """
    return _report_service.get_stock_in_report(
        db, start_date=start_date, end_date=end_date
    )


@router.get(
    "/stock-out",
    response_model=list[StockReportResponse],
    status_code=status.HTTP_200_OK,
)
def get_stock_out_report(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> list[StockReportResponse]:
    """Retrieve stock-out movement report with optional date range filter.

    Args:
        start_date: Optional inclusive lower bound for movement date.
        end_date: Optional inclusive upper bound for movement date.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        List of stock-out movements matching the given filters.
    """
    return _report_service.get_stock_out_report(
        db, start_date=start_date, end_date=end_date
    )


@router.get(
    "/requests",
    response_model=list[RequestReportResponse],
    status_code=status.HTTP_200_OK,
)
def get_requests_report(
    status: Optional[RequestStatus] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> list[RequestReportResponse]:
    """Retrieve requests report with optional status and date range filters.

    Args:
        status: Optional RequestStatus to filter by.
        start_date: Optional inclusive lower bound for request creation date.
        end_date: Optional inclusive upper bound for request creation date.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        List of requests matching the given filters.
    """
    return _report_service.get_requests_report(
        db, status=status, start_date=start_date, end_date=end_date
    )
