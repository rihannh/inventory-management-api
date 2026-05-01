"""
Pydantic schemas for AuditLog request and response payloads.

Defines:
- AuditLogResponse: schema for returning audit log data
- AuditLogFilter: schema for filtering audit log queries
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    """Schema for returning audit log data."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "user_id": 1,
                "action": "CREATE_ITEM",
                "description": "User admin_central created item 'Kertas A4'",
                "created_at": "2024-01-15T08:00:00",
            }
        },
    )

    id: int
    user_id: int
    action: str
    description: str
    created_at: datetime


class AuditLogFilter(BaseModel):
    """Schema for filtering audit log queries."""

    user_id: Optional[int] = None
    action: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
