"""
Service layer for request lifecycle management.

Handles:
- Creating item requests (Ruangan)
- Querying requests
- Status transitions with state-machine validation (Pengadaan)
- PIN-based completion with atomic stock deduction (Pengadaan)
"""

import secrets

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.request import Request, RequestStatus
from app.models.stock_movement import MovementType, StockMovement
from app.models.user import User
from app.repositories.item_repository import ItemRepository
from app.repositories.request_repository import RequestRepository
from app.schemas.request import RequestCreate
from app.services.audit_service import AuditService

# ---------------------------------------------------------------------------
# State machine: maps each status to the list of valid target statuses.
# COMPLETED and REJECTED are terminal — their lists are empty.
# ---------------------------------------------------------------------------
VALID_TRANSITIONS: dict[RequestStatus, list[RequestStatus]] = {
    RequestStatus.REQUESTED: [
        RequestStatus.PENDING,
        RequestStatus.APPROVED,
        RequestStatus.REJECTED,
    ],
    RequestStatus.PENDING: [
        RequestStatus.APPROVED,
        RequestStatus.REJECTED,
    ],
    RequestStatus.APPROVED: [RequestStatus.COMPLETED],
    RequestStatus.COMPLETED: [],  # Terminal
    RequestStatus.REJECTED: [],   # Terminal
}


class RequestService:
    """Handles request lifecycle business logic."""

    def __init__(self) -> None:
        self._request_repo = RequestRepository()
        self._item_repo = ItemRepository()
        self._audit_service = AuditService()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _validate_transition(
        self, current: RequestStatus, target: RequestStatus
    ) -> None:
        """Raise HTTP 400 if the status transition is not allowed.

        Args:
            current: The current status of the request.
            target: The desired target status.

        Raises:
            HTTPException 400: If the transition is invalid.
        """
        if target not in VALID_TRANSITIONS.get(current, []):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Transisi status dari {current.value} ke {target.value} tidak valid"
                ),
            )

    def _generate_secure_pin(self) -> str:
        """Generate a cryptographically secure 4-digit PIN.

        Returns:
            A zero-padded 4-character string, e.g. ``"0042"``.
        """
        return str(secrets.randbelow(10000)).zfill(4)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def create_request(
        self, db: Session, data: RequestCreate, current_user: User
    ) -> Request:
        """Create a new item request with status REQUESTED.

        Steps:
        1. Build a Request ORM object from the payload.
        2. Persist via repository.
        3. Log the creation via AuditService (same transaction).
        4. Commit and refresh, then return the request.

        Args:
            db: Active SQLAlchemy session.
            data: Validated RequestCreate payload.
            current_user: The authenticated Ruangan user.

        Returns:
            The newly created Request instance.
        """
        request = Request(
            user_id=current_user.id,
            item_id=data.item_id,
            requested_item_name=data.requested_item_name,
            quantity=data.quantity,
            reason=data.reason,
            status=RequestStatus.REQUESTED,
        )

        self._request_repo.create(db, request)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="REQUEST_CREATED",
            description=(
                f"Request dibuat oleh {current_user.username}: "
                f"qty={data.quantity}, reason='{data.reason}'"
            ),
        )

        db.commit()
        db.refresh(request)
        return request

    def get_requests_by_user(self, db: Session, user_id: int) -> list[Request]:
        """Return all requests belonging to a specific user.

        Args:
            db: Active SQLAlchemy session.
            user_id: Primary key of the user.

        Returns:
            List of Request instances for the given user.
        """
        return self._request_repo.get_by_user_id(db, user_id)

    def get_all_requests(self, db: Session) -> list[Request]:
        """Return all requests in the system.

        Args:
            db: Active SQLAlchemy session.

        Returns:
            List of all Request instances.
        """
        return self._request_repo.get_all(db)

    def get_request_by_id(self, db: Session, request_id: int) -> Request:
        """Retrieve a single request by ID.

        Args:
            db: Active SQLAlchemy session.
            request_id: Primary key of the request.

        Returns:
            The Request instance.

        Raises:
            HTTPException 404: If no request with the given ID exists.
        """
        request = self._request_repo.get_by_id(db, request_id)
        if request is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Request not found",
            )
        return request

    # ------------------------------------------------------------------
    # Status transitions
    # ------------------------------------------------------------------

    def update_status(
        self,
        db: Session,
        request_id: int,
        new_status: RequestStatus,
        current_user: User,
    ) -> "Request | dict":
        """Update the status of a request, enforcing the state machine.

        When transitioning to APPROVED:
        - item_id must be set (raises HTTP 400 otherwise).
        - A secure 4-digit PIN is generated and stored.
        - Returns a dict (ApprovalResponse shape) that includes pin_code.

        For all other transitions:
        - Returns the updated Request ORM instance.

        Args:
            db: Active SQLAlchemy session.
            request_id: Primary key of the request to update.
            new_status: The desired target status.
            current_user: The authenticated Pengadaan user.

        Returns:
            Updated Request instance, or a dict with pin_code when APPROVED.

        Raises:
            HTTPException 404: If the request is not found.
            HTTPException 400: If the transition is invalid or item_id is null on APPROVE.
        """
        request = self._request_repo.get_by_id(db, request_id)
        if request is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Request not found",
            )

        self._validate_transition(request.status, new_status)

        if new_status == RequestStatus.APPROVED:
            if request.item_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Barang harus ditentukan sebelum disetujui",
                )

            pin = self._generate_secure_pin()
            request.status = RequestStatus.APPROVED
            request.pin_code = pin

            self._audit_service.log(
                db=db,
                user_id=current_user.id,
                action="REQUEST_APPROVED",
                description=(
                    f"Request #{request_id} disetujui oleh {current_user.username}"
                ),
            )

            db.commit()
            db.refresh(request)

            # Return ApprovalResponse-compatible dict (includes pin_code)
            return {
                "id": request.id,
                "user_id": request.user_id,
                "item_id": request.item_id,
                "requested_item_name": request.requested_item_name,
                "quantity": request.quantity,
                "reason": request.reason,
                "status": request.status,
                "pin_code": request.pin_code,
                "created_at": request.created_at,
                "updated_at": request.updated_at,
            }

        else:
            request.status = new_status

            self._audit_service.log(
                db=db,
                user_id=current_user.id,
                action=f"REQUEST_{new_status.value}",
                description=(
                    f"Request #{request_id} diubah ke status {new_status.value} "
                    f"oleh {current_user.username}"
                ),
            )

            db.commit()
            db.refresh(request)
            return request

    # ------------------------------------------------------------------
    # Completion
    # ------------------------------------------------------------------

    def complete_request(
        self,
        db: Session,
        request_id: int,
        pin_code: str,
        current_user: User,
    ) -> Request:
        """Complete a request by validating the PIN and atomically updating stock.

        Steps:
        1. Fetch request → raise 404 if not found.
        2. Validate status == APPROVED → raise 400 if not.
        3. Validate PIN → raise 400 if mismatch.
        4. Fetch item → validate stock >= quantity → raise 400 if insufficient.
        5. Atomically:
           - Set request.status = COMPLETED
           - Deduct item.stock by request.quantity
           - Create StockMovement(type=OUT)
           - Log via AuditService
        6. Commit and refresh, then return the request.

        Args:
            db: Active SQLAlchemy session.
            request_id: Primary key of the request to complete.
            pin_code: The PIN provided by Pengadaan (confirmed from Ruangan).
            current_user: The authenticated Pengadaan user.

        Returns:
            The completed Request instance.

        Raises:
            HTTPException 404: If the request is not found.
            HTTPException 400: If status is not APPROVED, PIN is wrong, or stock is insufficient.
        """
        request = self._request_repo.get_by_id(db, request_id)
        if request is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Request not found",
            )

        if request.status != RequestStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Hanya permintaan berstatus APPROVED yang dapat diselesaikan",
            )

        if request.pin_code != pin_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PIN tidak valid",
            )

        item = self._item_repo.get_by_id(db, request.item_id)
        if item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found",
            )

        if item.stock < request.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stok tidak mencukupi untuk menyelesaikan permintaan",
            )

        # Atomic block: update request + deduct stock + create movement + audit
        request.status = RequestStatus.COMPLETED
        item.stock -= request.quantity

        movement = StockMovement(
            item_id=request.item_id,
            user_id=current_user.id,
            request_id=request.id,
            type=MovementType.OUT,
            quantity=request.quantity,
        )
        db.add(movement)

        self._audit_service.log(
            db=db,
            user_id=current_user.id,
            action="REQUEST_COMPLETED",
            description=(
                f"Request #{request_id} diselesaikan oleh Pengadaan "
                f"({current_user.username}), stok {item.name} berkurang "
                f"{request.quantity} {item.unit}"
            ),
        )

        db.commit()
        db.refresh(request)
        return request
