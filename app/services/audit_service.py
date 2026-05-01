"""
AuditService — inserts audit log entries into the active DB session.

The service intentionally does NOT call ``db.commit()``.  Committing is the
responsibility of the caller so that the audit entry and the primary operation
are persisted atomically in a single transaction.
"""

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


class AuditService:
    """Service responsible for recording audit log entries."""

    def log(
        self,
        db: Session,
        user_id: int,
        action: str,
        description: str,
    ) -> None:
        """Add an audit log entry to the active DB session.

        The entry is staged via ``db.add()`` but NOT committed.  The caller
        must call ``db.commit()`` (together with any other pending changes) to
        persist the entry atomically.

        Args:
            db: Active SQLAlchemy session shared with the calling service.
            user_id: ID of the user who performed the action.
            action: Short action identifier, e.g. ``"REQUEST_APPROVED"``.
            description: Human-readable description of what happened.
        """
        audit_entry = AuditLog(
            user_id=user_id,
            action=action,
            description=description,
        )
        db.add(audit_entry)
