"""
Authentication router.

Provides two login endpoints:
- POST /auth/login        — OAuth2 form-data (digunakan Swagger UI Authorize button)
- POST /auth/login/json   — JSON body (digunakan frontend / client API)
"""

from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.dependencies import get_db
from app.schemas.auth import LoginRequest, TokenResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])

_auth_service = AuthService()


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login (Swagger UI / form-data)",
    include_in_schema=True,
)
def login_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Login menggunakan OAuth2 form-data.

    Endpoint ini digunakan oleh Swagger UI Authorize button.
    Untuk frontend/client, gunakan POST /auth/login/json dengan JSON body.
    """
    result = _auth_service.login(db, form_data.username, form_data.password)
    return TokenResponse(**result)


@router.post(
    "/login/json",
    response_model=TokenResponse,
    summary="Login (JSON — untuk frontend)",
)
def login_json(
    body: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Login menggunakan JSON body.

    Endpoint ini digunakan oleh frontend atau client API manapun.

    Request body:
    ```json
    { "username": "admin", "password": "admin123" }
    ```
    """
    result = _auth_service.login(db, body.username, body.password)
    return TokenResponse(**result)
