"""
Pydantic schemas for Request request and response payloads.

Defines:
- RequestCreate: schema for creating a new item request
- RequestStatusUpdate: schema for updating request status
- RequestComplete: schema for completing a request with PIN
- RequestResponse: schema for returning request data (excludes pin_code)
- ApprovalResponse: extends RequestResponse, includes pin_code (only on APPROVED)
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, model_validator

from app.models.request import RequestStatus


class RequestCreate(BaseModel):
    """Schema for creating a new item request.

    Either item_id or requested_item_name must be provided.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "item_id": 1,
                "requested_item_name": None,
                "quantity": 5,
                "reason": "Kebutuhan operasional ruangan bulan ini",
            }
        }
    )

    item_id: Optional[int] = None
    requested_item_name: Optional[str] = None
    quantity: int
    reason: str

    @model_validator(mode="after")
    def validate_item_or_name(self) -> "RequestCreate":
        """Ensure item_id or requested_item_name is provided."""
        if self.item_id is None and not self.requested_item_name:
            raise ValueError(
                "requested_item_name wajib diisi jika item_id tidak disertakan"
            )
        return self


class RequestStatusUpdate(BaseModel):
    """Schema for updating the status of a request (PENDING, APPROVED, REJECTED)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "APPROVED",
            }
        }
    )

    status: RequestStatus


class RequestComplete(BaseModel):
    """Schema for completing a request by providing the PIN."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "pin_code": "1234",
            }
        }
    )

    pin_code: str


class RequestResponse(BaseModel):
    """Schema for returning request data. Excludes pin_code."""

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
                "status": "REQUESTED",
                "created_at": "2024-01-15T08:00:00",
                "updated_at": "2024-01-15T08:00:00",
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
    # pin_code is intentionally excluded here (CP-4)
    created_at: datetime
    updated_at: datetime


class ApprovalResponse(RequestResponse):
    """Schema returned when a request is approved. Includes pin_code."""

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
                "status": "APPROVED",
                "pin_code": "4782",
                "created_at": "2024-01-15T08:00:00",
                "updated_at": "2024-01-15T09:00:00",
            }
        },
    )

    pin_code: str
