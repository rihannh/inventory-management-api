"""
Pydantic schemas for Item request and response payloads.

Defines:
- ItemCreate: schema for creating a new item
- ItemUpdate: schema for updating an existing item (all fields optional)
- ItemResponse: schema for returning item data (includes stok_tersedia)
- StockUpdateRequest: schema for stock correction (stock >= 0)
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ItemCreate(BaseModel):
    """Schema for creating a new inventory item."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Kertas A4",
                "unit": "rim",
                "stock": 50,
            }
        }
    )

    name: str
    unit: str
    stock: int = 0


class ItemUpdate(BaseModel):
    """Schema for updating an existing item. All fields are optional."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Kertas A4 80gsm",
                "unit": "rim",
                "stock": 75,
            }
        }
    )

    name: Optional[str] = None
    unit: Optional[str] = None
    stock: Optional[int] = None


class ItemResponse(BaseModel):
    """Schema for returning item data, including calculated stok_tersedia."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Kertas A4",
                "unit": "rim",
                "stock": 50,
                "stok_tersedia": 45,
            }
        },
    )

    id: int
    name: str
    unit: str
    stock: int
    stok_tersedia: int


class StockUpdateRequest(BaseModel):
    """Schema for stock correction. stock must be >= 0."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "stock": 100,
            }
        }
    )

    stock: int = Field(..., ge=0)
