"""
Repository for AuditLog database operations.

All methods accept an active SQLAlchemy Session and do NOT commit — committing
is the responsibility of the calling service layer.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


class AuditLogRepository:
    """Encapsulates all database access for the AuditLog model."""

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def create(self, db: Session, audit_log: AuditLog) -> AuditLog:
        """Add a new AuditLog entry to the session.

        The caller is responsible for calling ``db.commit()`` and
        ``db.refresh(audit_log)`` after this method returns.

        Args:
            db: Active SQLAlchemy session.
            audit_log: Fully-populated AuditLog ORM instance to persist.

        Returns:
            The same AuditLog instance (not yet committed).
        """
        db.add(audit_log)
        return audit_log

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_all(self, db: Session) -> list[AuditLog]:
        """Return all audit log entries ordered by creation time descending.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of AuditLog instances (may be empty).
        """
        return db.query(AuditLog).order_by(AuditLog.created_at.desc()).all()

    def get_filtered(
        self,
        db: Session,
        user_id: int | None = None,
        action: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[AuditLog]:
        """Return audit log entries matching the given optional filters.

        All parameters are optional; only the provided ones are applied.

        Args:
            db: Active SQLAlchemy session.
            user_id: If provided, only return entries for this user.
            action: If provided, filter by action (case-insensitive contains match).
            start_date: If provided, only return entries with created_at >= start_date.
            end_date: If provided, only return entries with created_at <= end_date.

        Returns:
            List of matching AuditLog instances ordered by creation time descending.
        """
        query = db.query(AuditLog)

        if user_id is not None:
            query = query.filter(AuditLog.user_id == user_id)

        if action is not None:
            query = query.filter(AuditLog.action.ilike(f"%{action}%"))

        if start_date is not None:
            query = query.filter(AuditLog.created_at >= start_date)

        if end_date is not None:
            query = query.filter(AuditLog.created_at <= end_date)

        return query.order_by(AuditLog.created_at.desc()).all()
