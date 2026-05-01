"""
Pydantic schemas for Report request and response payloads.

Defines:
- ReportFilter: schema for filtering report queries
- StockReportResponse: schema for returning stock movement report data
- RequestReportResponse: schema for returning request report data
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.request import RequestStatus
from app.models.stock_movement import MovementType


class ReportFilter(BaseModel):
    """Schema for filtering report queries."""

    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[RequestStatus] = None


class StockReportResponse(BaseModel):
    """Schema for returning stock movement report data (same as StockMovementResponse)."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "item_id": 1,
                "user_id": 2,
                "request_id": None,
                "type": "IN",
                "quantity": 20,
                "receipt_url": "https://storage.example.com/receipts/receipt-001.pdf",
                "created_at": "2024-01-15T08:00:00",
            }
        },
    )

    id: int
    item_id: int
    user_id: int
    request_id: Optional[int] = None
    type: MovementType
    quantity: int
    receipt_url: Optional[str] = None
    created_at: datetime


class RequestReportResponse(BaseModel):
    """Schema for returning request report data (same as RequestResponse)."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "user_id": 3,
                "item_id": 1,
                "requested_item_name": None,
                "quantity": 5,
                "reason": "Kebutuhan operasional ruangan bulan ini",
                "status": "COMPLETED",
                "created_at": "2024-01-15T08:00:00",
                "updated_at": "2024-01-15T10:00:00",
            }
        },
    )

    id: int
    user_id: int
    item_id: Optional[int] = None
    requested_item_name: Optional[str] = None
    quantity: int
    reason: str
    status: RequestStatus
    created_at: datetime
    updated_at: datetime
