"""
Request management router.

Provides endpoints for the full lifecycle of item requests:
- Ruangan can create requests and view their own requests.
- Pengadaan can view all requests, update status, and complete requests.

Role access:
- RUANGAN: POST /requests, GET /requests/my, GET /requests/my/{request_id}
- PENGADAAN: GET /requests, PATCH /requests/{request_id}/status,
             POST /requests/{request_id}/complete
"""

from typing import Union

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.user import User, UserRole
from app.schemas.request import (
    ApprovalResponse,
    RequestComplete,
    RequestCreate,
    RequestResponse,
    RequestStatusUpdate,
)
from app.services.request_service import RequestService

router = APIRouter(prefix="/requests", tags=["Requests"])

_request_service = RequestService()


@router.post("", response_model=RequestResponse, status_code=status.HTTP_201_CREATED)
def create_request(
    body: RequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RUANGAN)),
) -> RequestResponse:
    """Create a new item request.

    The request is created with status REQUESTED. The user_id is taken
    automatically from the authenticated user's JWT token.

    Args:
        body: Request creation payload (item_id or requested_item_name, quantity, reason).
        db: Active database session (injected by get_db).
        current_user: Authenticated RUANGAN user.

    Returns:
        The newly created request.

    Raises:
        HTTPException 422: If neither item_id nor requested_item_name is provided.
    """
    request = _request_service.create_request(db, body, current_user)
    return RequestResponse.model_validate(request)


@router.get("", response_model=list[RequestResponse], status_code=status.HTTP_200_OK)
def get_all_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> list[RequestResponse]:
    """Retrieve all item requests from all users.

    Args:
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        List of all requests (pin_code excluded).
    """
    requests = _request_service.get_all_requests(db)
    return [RequestResponse.model_validate(r) for r in requests]


@router.get(
    "/my", response_model=list[RequestResponse], status_code=status.HTTP_200_OK
)
def get_my_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RUANGAN)),
) -> list[RequestResponse]:
    """Retrieve all requests belonging to the currently authenticated Ruangan user.

    Args:
        db: Active database session (injected by get_db).
        current_user: Authenticated RUANGAN user.

    Returns:
        List of requests owned by the current user.
    """
    requests = _request_service.get_requests_by_user(db, current_user.id)
    return [RequestResponse.model_validate(r) for r in requests]


@router.get(
    "/my/{request_id}",
    response_model=RequestResponse,
    status_code=status.HTTP_200_OK,
)
def get_my_request_by_id(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.RUANGAN)),
) -> RequestResponse:
    """Retrieve a specific request by ID, only if it belongs to the current user.

    Args:
        request_id: Primary key of the request to retrieve.
        db: Active database session (injected by get_db).
        current_user: Authenticated RUANGAN user.

    Returns:
        The requested item request.

    Raises:
        HTTPException 404: If no request with the given ID exists.
        HTTPException 403: If the request belongs to a different user.
    """
    request = _request_service.get_request_by_id(db, request_id)
    if request.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: access denied",
        )
    return RequestResponse.model_validate(request)


@router.patch(
    "/{request_id}/status",
    response_model=Union[ApprovalResponse, RequestResponse],
    status_code=status.HTTP_200_OK,
)
def update_request_status(
    request_id: int,
    body: RequestStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> Union[ApprovalResponse, RequestResponse]:
    """Update the status of a request (state machine enforced).

    When the new status is APPROVED, the response includes the generated
    pin_code (ApprovalResponse). For all other transitions, a standard
    RequestResponse is returned (without pin_code).

    Args:
        request_id: Primary key of the request to update.
        body: Status update payload containing the target status.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        ApprovalResponse (with pin_code) if status is APPROVED,
        otherwise RequestResponse.

    Raises:
        HTTPException 404: If the request is not found.
        HTTPException 400: If the status transition is invalid.
        HTTPException 400: If approving a request with no item_id set.
    """
    result = _request_service.update_status(db, request_id, body.status, current_user)
    if isinstance(result, dict):
        return ApprovalResponse(**result)
    return RequestResponse.model_validate(result)


@router.post(
    "/{request_id}/complete",
    response_model=RequestResponse,
    status_code=status.HTTP_200_OK,
)
def complete_request(
    request_id: int,
    body: RequestComplete,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.PENGADAAN)),
) -> RequestResponse:
    """Complete a request by validating the PIN provided by Ruangan.

    Atomically: marks the request as COMPLETED, deducts stock from the item,
    and creates a StockMovement record of type OUT.

    Args:
        request_id: Primary key of the request to complete.
        body: Completion payload containing the pin_code.
        db: Active database session (injected by get_db).
        current_user: Authenticated PENGADAAN user.

    Returns:
        The completed request.

    Raises:
        HTTPException 404: If the request is not found.
        HTTPException 400: If the request is not in APPROVED status.
        HTTPException 400: If the PIN does not match.
        HTTPException 400: If stock is insufficient.
    """
    request = _request_service.complete_request(
        db, request_id, body.pin_code, current_user
    )
    return RequestResponse.model_validate(request)
