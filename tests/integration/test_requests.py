"""
Integration tests for request lifecycle endpoints.

Tests cover:
- Buat request dengan item_id valid → HTTP 201, status REQUESTED
- Buat request dengan item_id null + requested_item_name → HTTP 201
- Buat request dengan item_id null + tanpa requested_item_name → HTTP 422
- Pengadaan update status ke PENDING → HTTP 200
- Pengadaan update status ke APPROVED → HTTP 200 + pin_code dalam response
- Response APPROVED mengandung pin_code
- GET request tidak mengandung pin_code
- Pengadaan complete request dengan PIN benar → HTTP 200, status COMPLETED
- Pengadaan complete request dengan PIN salah → HTTP 400
- Complete request yang tidak berstatus APPROVED → HTTP 400
- Ruangan tidak bisa akses endpoint complete → HTTP 403
- Ruangan tidak bisa akses request milik user lain → HTTP 403
- Pengadaan tidak bisa approve request dengan item_id null → HTTP 400
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password, create_access_token
from app.models.item import Item
from app.models.user import User, UserRole

REQUESTS_URL = "/api/v1/requests"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_ruangan_user(db: Session, username: str) -> User:
    """Create a Ruangan user and return the ORM instance."""
    user = User(
        name=f"Ruangan {username}",
        username=username,
        password_hash=hash_password("password123"),
        role=UserRole.RUANGAN,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _get_ruangan_token(db: Session, username: str) -> str:
    """Create a Ruangan user and return a JWT token for them."""
    user = _create_ruangan_user(db, username)
    return create_access_token({"user_id": user.id, "role": user.role.value})


# ---------------------------------------------------------------------------
# Tests: Membuat request (POST /requests)
# ---------------------------------------------------------------------------


class TestCreateRequest:
    def test_create_request_with_valid_item_id_returns_201(
        self,
        client: TestClient,
        ruangan_token: str,
        sample_item: Item,
    ):
        """Buat request dengan item_id valid → HTTP 201, status REQUESTED."""
        response = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 5,
                "reason": "Kebutuhan operasional",
            },
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["item_id"] == sample_item.id
        assert body["status"] == "REQUESTED"
        assert body["quantity"] == 5
        assert "id" in body

    def test_create_request_with_null_item_id_and_name_returns_201(
        self,
        client: TestClient,
        ruangan_token: str,
    ):
        """Buat request dengan item_id null + requested_item_name → HTTP 201."""
        response = client.post(
            REQUESTS_URL,
            json={
                "item_id": None,
                "requested_item_name": "Barang Baru Belum Ada",
                "quantity": 3,
                "reason": "Perlu barang baru",
            },
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["item_id"] is None
        assert body["requested_item_name"] == "Barang Baru Belum Ada"
        assert body["status"] == "REQUESTED"

    def test_create_request_with_null_item_id_and_no_name_returns_422(
        self,
        client: TestClient,
        ruangan_token: str,
    ):
        """Buat request dengan item_id null + tanpa requested_item_name → HTTP 422."""
        response = client.post(
            REQUESTS_URL,
            json={
                "item_id": None,
                "quantity": 3,
                "reason": "Perlu barang",
            },
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 422


# ---------------------------------------------------------------------------
# Tests: Update status (PATCH /requests/{id}/status)
# ---------------------------------------------------------------------------


class TestUpdateRequestStatus:
    def test_pengadaan_update_status_to_pending_returns_200(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Pengadaan update status ke PENDING → HTTP 200."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_pending_test")

        # Create a request
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 2,
                "reason": "Test pending",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Update to PENDING
        response = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "PENDING"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "PENDING"

    def test_pengadaan_update_status_to_approved_returns_200_with_pin_code(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Pengadaan update status ke APPROVED → HTTP 200 + pin_code dalam response."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_approve_test")

        # Create a request
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 2,
                "reason": "Test approve",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Update to APPROVED
        response = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "APPROVED"
        assert "pin_code" in body
        assert body["pin_code"] is not None

    def test_approved_response_contains_pin_code(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Response APPROVED mengandung pin_code."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_pin_test")

        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Test pin",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        approve_resp = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )

        assert approve_resp.status_code == 200
        body = approve_resp.json()
        assert "pin_code" in body
        # PIN should be a 4-digit string
        assert len(body["pin_code"]) == 4
        assert body["pin_code"].isdigit()

    def test_pengadaan_cannot_approve_request_with_null_item_id_returns_400(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
    ):
        """Pengadaan tidak bisa approve request dengan item_id null → HTTP 400."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_null_item_test")

        # Create a request without item_id
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "requested_item_name": "Barang Tidak Ada",
                "quantity": 2,
                "reason": "Test null item approve",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Try to approve → should fail because item_id is null
        response = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 400


# ---------------------------------------------------------------------------
# Tests: GET request tidak mengandung pin_code
# ---------------------------------------------------------------------------


class TestGetRequestNoPinCode:
    def test_get_my_requests_does_not_contain_pin_code(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /requests/my tidak mengandung pin_code."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_get_no_pin")

        # Create and approve a request to ensure pin_code exists in DB
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Test no pin in GET",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Approve to generate pin_code
        client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )

        # GET /requests/my should not expose pin_code
        get_resp = client.get(
            f"{REQUESTS_URL}/my",
            headers=_auth_headers(ruangan_token),
        )
        assert get_resp.status_code == 200
        requests_list = get_resp.json()
        assert len(requests_list) >= 1
        for req in requests_list:
            assert "pin_code" not in req

    def test_get_all_requests_does_not_contain_pin_code(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /requests (Pengadaan) tidak mengandung pin_code."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_get_all_no_pin")

        # Create and approve a request
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Test no pin in GET all",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Approve to generate pin_code
        client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )

        # GET /requests should not expose pin_code
        get_resp = client.get(
            REQUESTS_URL,
            headers=_auth_headers(pengadaan_token),
        )
        assert get_resp.status_code == 200
        requests_list = get_resp.json()
        assert len(requests_list) >= 1
        for req in requests_list:
            assert "pin_code" not in req


# ---------------------------------------------------------------------------
# Tests: Complete request (POST /requests/{id}/complete)
# ---------------------------------------------------------------------------


class TestCompleteRequest:
    def _create_and_approve_request(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
        username: str,
    ) -> tuple[int, str]:
        """Helper: create a request and approve it, returning (request_id, pin_code)."""
        ruangan_token = _get_ruangan_token(test_db, username)

        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 2,
                "reason": "Test complete",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        approve_resp = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )
        assert approve_resp.status_code == 200
        pin_code = approve_resp.json()["pin_code"]

        return request_id, pin_code

    def test_complete_request_with_correct_pin_returns_200_and_completed(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Pengadaan complete request dengan PIN benar → HTTP 200, status COMPLETED."""
        request_id, pin_code = self._create_and_approve_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_complete_ok"
        )

        response = client.post(
            f"{REQUESTS_URL}/{request_id}/complete",
            json={"pin_code": pin_code},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "COMPLETED"

    def test_complete_request_with_wrong_pin_returns_400(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Pengadaan complete request dengan PIN salah → HTTP 400."""
        request_id, pin_code = self._create_and_approve_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_wrong_pin"
        )

        # Use a wrong PIN (invert the correct one)
        wrong_pin = "0000" if pin_code != "0000" else "1111"

        response = client.post(
            f"{REQUESTS_URL}/{request_id}/complete",
            json={"pin_code": wrong_pin},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 400

    def test_complete_request_not_in_approved_status_returns_400(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Complete request yang tidak berstatus APPROVED → HTTP 400."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_not_approved")

        # Create a request (status = REQUESTED, not APPROVED)
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Test not approved",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Try to complete without approving first
        response = client.post(
            f"{REQUESTS_URL}/{request_id}/complete",
            json={"pin_code": "1234"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 400

    def test_ruangan_cannot_access_complete_endpoint_returns_403(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Ruangan tidak bisa akses endpoint complete (POST /requests/{id}/complete) → HTTP 403."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_no_complete")

        # Create and approve a request
        request_id, pin_code = self._create_and_approve_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_no_complete_owner"
        )

        # Ruangan tries to complete → should be forbidden
        response = client.post(
            f"{REQUESTS_URL}/{request_id}/complete",
            json={"pin_code": pin_code},
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403


# ---------------------------------------------------------------------------
# Tests: Akses kontrol Ruangan
# ---------------------------------------------------------------------------


class TestRuanganAccessControl:
    def test_ruangan_cannot_access_other_users_request_returns_403(
        self,
        client: TestClient,
        test_db: Session,
        sample_item: Item,
    ):
        """Ruangan tidak bisa akses request milik user lain → HTTP 403."""
        # Create two different Ruangan users
        ruangan_token_1 = _get_ruangan_token(test_db, "ruangan_owner_1")
        ruangan_token_2 = _get_ruangan_token(test_db, "ruangan_other_2")

        # User 1 creates a request
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Request milik user 1",
            },
            headers=_auth_headers(ruangan_token_1),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # User 2 tries to access user 1's request → should be forbidden
        response = client.get(
            f"{REQUESTS_URL}/my/{request_id}",
            headers=_auth_headers(ruangan_token_2),
        )

        assert response.status_code == 403
