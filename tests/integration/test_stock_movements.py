"""
Integration tests for stock movement endpoints.

Tests cover:
- Pengadaan tambah stok masuk dengan receipt_url → HTTP 201, stok bertambah
- Tambah stok tanpa receipt_url → HTTP 422
- Tambah stok dengan quantity negatif → HTTP 422
- Tambah stok dengan item_id tidak ada → HTTP 404
- GET riwayat mutasi → HTTP 200
"""

import pytest
from fastapi.testclient import TestClient

from app.models.item import Item

STOCK_MOVEMENTS_URL = "/api/v1/stock-movements"
STOCK_IN_URL = f"{STOCK_MOVEMENTS_URL}/in"
ITEMS_URL = "/api/v1/items"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _stock_in_payload(
    item_id: int,
    quantity: int = 10,
    receipt_url: str = "https://example.com/receipt/001.pdf",
) -> dict:
    return {
        "item_id": item_id,
        "quantity": quantity,
        "receipt_url": receipt_url,
    }


# ---------------------------------------------------------------------------
# Tests: stok masuk
# ---------------------------------------------------------------------------


class TestStockIn:
    def test_add_stock_in_with_receipt_url_returns_201(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """POST /stock-movements/in oleh Pengadaan dengan receipt_url harus mengembalikan HTTP 201."""
        initial_stock = sample_item.stock

        response = client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(sample_item.id, quantity=20),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["item_id"] == sample_item.id
        assert body["quantity"] == 20
        assert body["receipt_url"] == "https://example.com/receipt/001.pdf"
        assert body["type"] == "IN"
        assert "id" in body

    def test_add_stock_in_increases_item_stock(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Setelah POST /stock-movements/in, stok item harus bertambah."""
        initial_stock = sample_item.stock  # 100

        client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(sample_item.id, quantity=50),
            headers=_auth_headers(pengadaan_token),
        )

        # Verify stock increased via GET /items/{id}
        get_resp = client.get(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )
        assert get_resp.status_code == 200
        assert get_resp.json()["stock"] == initial_stock + 50

    def test_add_stock_in_without_receipt_url_returns_422(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """POST /stock-movements/in tanpa receipt_url harus mengembalikan HTTP 422."""
        payload = {
            "item_id": sample_item.id,
            "quantity": 10,
        }

        response = client.post(
            STOCK_IN_URL,
            json=payload,
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 422

    def test_add_stock_in_with_empty_receipt_url_returns_422(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """POST /stock-movements/in dengan receipt_url kosong harus mengembalikan HTTP 422."""
        response = client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(sample_item.id, receipt_url="   "),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 422

    def test_add_stock_in_with_negative_quantity_returns_422(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """POST /stock-movements/in dengan quantity negatif harus mengembalikan HTTP 422."""
        response = client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(sample_item.id, quantity=-5),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 422

    def test_add_stock_in_with_zero_quantity_returns_422(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """POST /stock-movements/in dengan quantity=0 harus mengembalikan HTTP 422."""
        response = client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(sample_item.id, quantity=0),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 422

    def test_add_stock_in_with_nonexistent_item_returns_404(
        self,
        client: TestClient,
        pengadaan_token: str,
    ):
        """POST /stock-movements/in dengan item_id tidak ada harus mengembalikan HTTP 404."""
        response = client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(item_id=99999, quantity=10),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 404


# ---------------------------------------------------------------------------
# Tests: GET riwayat mutasi
# ---------------------------------------------------------------------------


class TestGetStockMovements:
    def test_get_all_movements_returns_200(
        self,
        client: TestClient,
        pengadaan_token: str,
    ):
        """GET /stock-movements oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.get(
            STOCK_MOVEMENTS_URL,
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_all_movements_contains_created_movement(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /stock-movements harus mengembalikan movement yang baru dibuat."""
        # Create a stock-in movement first
        post_resp = client.post(
            STOCK_IN_URL,
            json=_stock_in_payload(sample_item.id, quantity=15),
            headers=_auth_headers(pengadaan_token),
        )
        assert post_resp.status_code == 201
        created_id = post_resp.json()["id"]

        # Retrieve all movements
        get_resp = client.get(
            STOCK_MOVEMENTS_URL,
            headers=_auth_headers(pengadaan_token),
        )

        assert get_resp.status_code == 200
        movements = get_resp.json()
        ids = [m["id"] for m in movements]
        assert created_id in ids
