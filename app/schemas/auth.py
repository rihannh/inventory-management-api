"""
Pydantic schemas for authentication endpoints.
"""

from pydantic import BaseModel, ConfigDict


class LoginRequest(BaseModel):
    """Request body for the login endpoint."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "username": "admin_central",
                "password": "password123",
            }
        }
    )

    username: str
    password: str


class TokenResponse(BaseModel):
    """Response body returned after a successful login."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer",
            }
        }
    )

    access_token: str
    token_type: str
