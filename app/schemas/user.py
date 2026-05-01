"""
Pydantic schemas for User request and response payloads.

Defines:
- UserCreate: schema for creating a new user
- UserUpdate: schema for updating an existing user (all fields optional)
- UserResponse: schema for returning user data (excludes password_hash)
"""

from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.models.user import UserRole


class UserCreate(BaseModel):
    """Schema for creating a new user account."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Budi Santoso",
                "username": "budi_pengadaan",
                "password": "securepassword",
                "role": "pengadaan",
                "division_id": 1,
            }
        }
    )

    name: str
    username: str
    password: str
    role: UserRole
    division_id: Optional[int] = None


class UserUpdate(BaseModel):
    """Schema for updating an existing user. All fields are optional."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Budi Santoso Updated",
                "is_active": True,
            }
        }
    )

    name: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[UserRole] = None
    division_id: Optional[int] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """Schema for returning user data. Excludes password_hash."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "name": "Budi Santoso",
                "username": "budi_pengadaan",
                "role": "pengadaan",
                "division_id": 1,
                "is_active": True,
            }
        },
    )

    id: int
    name: str
    username: str
    role: UserRole
    division_id: Optional[int] = None
    is_active: bool
