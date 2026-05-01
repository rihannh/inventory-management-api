"""
Integration tests for item management endpoints.

Tests cover:
- CRUD lengkap oleh Pengadaan → semua berhasil
- GET oleh Ruangan → berhasil
- POST/PUT/DELETE oleh Ruangan → HTTP 403
- Response GET mengandung field stok_tersedia
- stok_tersedia berkurang setelah ada request APPROVED
- stok_tersedia kembali normal setelah request COMPLETED
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password, create_access_token
from app.models.item import Item
from app.models.user import User, UserRole

ITEMS_URL = "/api/v1/items"
REQUESTS_URL = "/api/v1/requests"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _new_item_payload(name: str = "Pulpen", unit: str = "pcs", stock: int = 50) -> dict:
    return {"name": name, "unit": unit, "stock": stock}


def _create_ruangan_user(db: Session, username: str = "ruangan_test_user") -> User:
    """Create a Ruangan user and return the ORM instance."""
    user = User(
        name="Ruangan Test",
        username=username,
        password_hash=hash_password("password123"),
        role=UserRole.RUANGAN,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _get_ruangan_token(db: Session, username: str = "ruangan_test_user") -> str:
    """Create a Ruangan user and return a JWT token for them."""
    user = _create_ruangan_user(db, username)
    return create_access_token({"user_id": user.id, "role": user.role.value})


# ---------------------------------------------------------------------------
# Tests: CRUD oleh Pengadaan → berhasil
# ---------------------------------------------------------------------------


class TestPengadaanCRUD:
    def test_create_item_returns_201(
        self, client: TestClient, pengadaan_token: str
    ):
        """POST /items oleh Pengadaan harus mengembalikan HTTP 201."""
        response = client.post(
            ITEMS_URL,
            json=_new_item_payload("Kertas HVS"),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["name"] == "Kertas HVS"
        assert body["unit"] == "pcs"
        assert body["stock"] == 50
        assert "id" in body

    def test_get_all_items_returns_200(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """GET /items oleh Pengadaan harus mengembalikan HTTP 200 dan list."""
        response = client.get(
            ITEMS_URL,
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)
        assert len(response.json()) >= 1

    def test_get_item_by_id_returns_200(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """GET /items/{id} oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.get(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert response.json()["id"] == sample_item.id

    def test_update_item_returns_200(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """PUT /items/{id} oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.put(
            f"{ITEMS_URL}/{sample_item.id}",
            json={"name": "Kertas A4 Updated"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Kertas A4 Updated"

    def test_delete_item_returns_200(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """DELETE /items/{id} oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.delete(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200

    def test_delete_item_then_get_returns_404(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """Setelah DELETE, GET /items/{id} harus mengembalikan HTTP 404."""
        client.delete(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )

        get_resp = client.get(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )
        assert get_resp.status_code == 404

    def test_update_stock_returns_200(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """PUT /items/{id}/stock oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.put(
            f"{ITEMS_URL}/{sample_item.id}/stock",
            json={"stock": 200},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert response.json()["stock"] == 200


# ---------------------------------------------------------------------------
# Tests: GET oleh Ruangan → berhasil
# ---------------------------------------------------------------------------


class TestRuanganReadAccess:
    def test_get_all_items_by_ruangan_returns_200(
        self, client: TestClient, ruangan_token: str, sample_item: Item
    ):
        """GET /items oleh Ruangan harus mengembalikan HTTP 200."""
        response = client.get(
            ITEMS_URL,
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_item_by_id_by_ruangan_returns_200(
        self, client: TestClient, ruangan_token: str, sample_item: Item
    ):
        """GET /items/{id} oleh Ruangan harus mengembalikan HTTP 200."""
        response = client.get(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 200
        assert response.json()["id"] == sample_item.id


# ---------------------------------------------------------------------------
# Tests: POST/PUT/DELETE oleh Ruangan → HTTP 403
# ---------------------------------------------------------------------------


class TestRuanganForbiddenAccess:
    def test_create_item_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str
    ):
        """POST /items oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.post(
            ITEMS_URL,
            json=_new_item_payload(),
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_update_item_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str, sample_item: Item
    ):
        """PUT /items/{id} oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.put(
            f"{ITEMS_URL}/{sample_item.id}",
            json={"name": "Hacked Name"},
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_delete_item_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str, sample_item: Item
    ):
        """DELETE /items/{id} oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.delete(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_update_stock_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str, sample_item: Item
    ):
        """PUT /items/{id}/stock oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.put(
            f"{ITEMS_URL}/{sample_item.id}/stock",
            json={"stock": 999},
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403


# ---------------------------------------------------------------------------
# Tests: response GET mengandung field stok_tersedia
# ---------------------------------------------------------------------------


class TestStokTersediaField:
    def test_get_all_items_contains_stok_tersedia(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """Response GET /items harus mengandung field stok_tersedia di setiap item."""
        response = client.get(
            ITEMS_URL,
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        items = response.json()
        assert len(items) >= 1
        for item in items:
            assert "stok_tersedia" in item

    def test_get_item_by_id_contains_stok_tersedia(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """Response GET /items/{id} harus mengandung field stok_tersedia."""
        response = client.get(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        body = response.json()
        assert "stok_tersedia" in body

    def test_stok_tersedia_equals_stock_when_no_approved_requests(
        self, client: TestClient, pengadaan_token: str, sample_item: Item
    ):
        """stok_tersedia harus sama dengan stock jika tidak ada request APPROVED."""
        response = client.get(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["stok_tersedia"] == body["stock"]


# ---------------------------------------------------------------------------
# Tests: stok_tersedia berkurang setelah request APPROVED,
#         kembali normal setelah request COMPLETED
# ---------------------------------------------------------------------------


class TestStokTersediaDynamic:
    """Tests that verify stok_tersedia changes correctly through the request lifecycle."""

    def _setup_item_and_ruangan(
        self, client: TestClient, test_db: Session, pengadaan_token: str
    ) -> tuple[dict, str]:
        """Create an item with stock=100 and a Ruangan user token.

        Returns:
            Tuple of (item_body, ruangan_token).
        """
        # Create item with stock=100
        item_resp = client.post(
            ITEMS_URL,
            json={"name": "Barang Test Stok", "unit": "pcs", "stock": 100},
            headers=_auth_headers(pengadaan_token),
        )
        assert item_resp.status_code == 201
        item_body = item_resp.json()

        # Create a dedicated Ruangan user for this test
        ruangan_token = _get_ruangan_token(test_db, username="ruangan_stok_test")

        return item_body, ruangan_token

    def test_stok_tersedia_decreases_after_request_approved(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
    ):
        """stok_tersedia harus berkurang setelah ada request APPROVED."""
        item_body, ruangan_token = self._setup_item_and_ruangan(
            client, test_db, pengadaan_token
        )
        item_id = item_body["id"]
        initial_stok_tersedia = item_body["stok_tersedia"]  # should be 100

        # Ruangan creates a request for 30 units
        request_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": item_id,
                "quantity": 30,
                "reason": "Kebutuhan operasional",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert request_resp.status_code == 201
        request_id = request_resp.json()["id"]

        # Verify stok_tersedia unchanged while status is REQUESTED
        get_resp = client.get(
            f"{ITEMS_URL}/{item_id}",
            headers=_auth_headers(pengadaan_token),
        )
        assert get_resp.json()["stok_tersedia"] == initial_stok_tersedia

        # Pengadaan approves the request
        approve_resp = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )
        assert approve_resp.status_code == 200

        # stok_tersedia should now be 100 - 30 = 70
        get_resp = client.get(
            f"{ITEMS_URL}/{item_id}",
            headers=_auth_headers(pengadaan_token),
        )
        body = get_resp.json()
        assert body["stok_tersedia"] == initial_stok_tersedia - 30

    def test_stok_tersedia_returns_to_normal_after_request_completed(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
    ):
        """stok_tersedia harus kembali normal setelah request COMPLETED.

        After COMPLETED:
        - stock decreases by quantity (physical deduction)
        - No more APPROVED requests for this item
        - stok_tersedia = new_stock (no pending approved requests)
        """
        item_body, ruangan_token = self._setup_item_and_ruangan(
            client, test_db, pengadaan_token
        )
        item_id = item_body["id"]
        initial_stock = item_body["stock"]  # 100

        # Ruangan creates a request for 30 units
        request_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": item_id,
                "quantity": 30,
                "reason": "Kebutuhan operasional",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert request_resp.status_code == 201
        request_id = request_resp.json()["id"]

        # Pengadaan approves the request → get pin_code
        approve_resp = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )
        assert approve_resp.status_code == 200
        pin_code = approve_resp.json()["pin_code"]

        # Verify stok_tersedia decreased after APPROVED
        get_resp = client.get(
            f"{ITEMS_URL}/{item_id}",
            headers=_auth_headers(pengadaan_token),
        )
        assert get_resp.json()["stok_tersedia"] == initial_stock - 30

        # Pengadaan completes the request using the PIN
        complete_resp = client.post(
            f"{REQUESTS_URL}/{request_id}/complete",
            json={"pin_code": pin_code},
            headers=_auth_headers(pengadaan_token),
        )
        assert complete_resp.status_code == 200
        assert complete_resp.json()["status"] == "COMPLETED"

        # After COMPLETED:
        # - stock is now 100 - 30 = 70 (physical deduction)
        # - No APPROVED requests remain
        # - stok_tersedia should equal the new stock (70)
        get_resp = client.get(
            f"{ITEMS_URL}/{item_id}",
            headers=_auth_headers(pengadaan_token),
        )
        body = get_resp.json()
        expected_stock = initial_stock - 30  # 70
        assert body["stock"] == expected_stock
        assert body["stok_tersedia"] == expected_stock  # no more APPROVED requests

    def test_stok_tersedia_in_list_decreases_after_approved(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
    ):
        """GET /items list juga harus mencerminkan stok_tersedia yang berkurang setelah APPROVED."""
        item_body, ruangan_token = self._setup_item_and_ruangan(
            client, test_db, pengadaan_token
        )
        item_id = item_body["id"]

        # Ruangan creates a request for 20 units
        request_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": item_id,
                "quantity": 20,
                "reason": "Kebutuhan ruangan",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert request_resp.status_code == 201
        request_id = request_resp.json()["id"]

        # Pengadaan approves
        approve_resp = client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "APPROVED"},
            headers=_auth_headers(pengadaan_token),
        )
        assert approve_resp.status_code == 200

        # Check stok_tersedia in the list response
        list_resp = client.get(
            ITEMS_URL,
            headers=_auth_headers(pengadaan_token),
        )
        assert list_resp.status_code == 200
        items = list_resp.json()
        target = next((i for i in items if i["id"] == item_id), None)
        assert target is not None
        assert target["stok_tersedia"] == 100 - 20  # 80
