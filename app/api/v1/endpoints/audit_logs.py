"""
Audit log router.

Provides read-only endpoints for querying audit log entries.
All endpoints are restricted to ADMIN_CENTRAL role.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.schemas.audit_log import AuditLogResponse

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])

_audit_log_repo = AuditLogRepository()


@router.get("", response_model=list[AuditLogResponse], status_code=status.HTTP_200_OK)
def get_audit_logs(
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.ADMIN_CENTRAL)),
) -> list[AuditLogResponse]:
    """Retrieve audit log entries with optional filtering.

    Args:
        user_id: Filter by the user who performed the action.
        action: Filter by action name (case-insensitive partial match).
        start_date: Only return entries created on or after this datetime.
        end_date: Only return entries created on or before this datetime.
        db: Active database session (injected by get_db).
        current_user: Authenticated ADMIN_CENTRAL user.

    Returns:
        List of audit log entries ordered by creation time descending.
    """
    any_filter = any(f is not None for f in (user_id, action, start_date, end_date))

    if any_filter:
        return _audit_log_repo.get_filtered(
            db,
            user_id=user_id,
            action=action,
            start_date=start_date,
            end_date=end_date,
        )

    return _audit_log_repo.get_all(db)
