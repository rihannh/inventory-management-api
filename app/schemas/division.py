"""
Pydantic schemas for Division request and response payloads.

Defines:
- DivisionCreate: schema for creating a new division
- DivisionUpdate: schema for updating an existing division (all fields optional)
- DivisionResponse: schema for returning division data
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict


class DivisionCreate(BaseModel):
    """Schema for creating a new division."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Divisi Keuangan",
            }
        }
    )

    name: str


class DivisionUpdate(BaseModel):
    """Schema for updating an existing division. All fields are optional."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Divisi Keuangan & Akuntansi",
            }
        }
    )

    name: Optional[str] = None


class DivisionResponse(BaseModel):
    """Schema for returning division data."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Divisi Keuangan",
            }
        },
    )

    id: int
    name: str
