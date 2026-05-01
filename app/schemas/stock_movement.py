"""
Pydantic schemas for StockMovement request and response payloads.

Defines:
- StockInCreate: schema for recording a stock-in movement
- StockMovementResponse: schema for returning stock movement data
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

from app.models.stock_movement import MovementType


class StockInCreate(BaseModel):
    """Schema for creating a stock-in movement."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "item_id": 1,
                "quantity": 20,
                "receipt_url": "https://storage.example.com/receipts/receipt-001.pdf",
            }
        }
    )

    item_id: int
    quantity: int
    receipt_url: str

    @field_validator("quantity")
    @classmethod
    def quantity_must_be_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("quantity harus bernilai positif")
        return v

    @field_validator("receipt_url")
    @classmethod
    def receipt_url_must_not_be_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("receipt_url wajib diisi untuk stok masuk")
        return v


class StockMovementResponse(BaseModel):
    """Schema for returning stock movement data."""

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
