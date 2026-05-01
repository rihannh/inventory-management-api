"""
Integration tests for reports endpoints.

Tests cover:
- GET /reports/stock-in → HTTP 200 dengan data yang benar
- GET /reports/stock-out → HTTP 200 dengan data yang benar
- GET /reports/requests dengan filter status → HTTP 200
- Filter tanggal berfungsi dengan benar
- Ruangan tidak bisa akses endpoint reports → HTTP 403
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password, create_access_token
from app.models.item import Item
from app.models.user import User, UserRole

REPORTS_URL = "/api/v1/reports"
STOCK_IN_URL = "/api/v1/stock-movements/in"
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


def _create_stock_in(
    client: TestClient,
    pengadaan_token: str,
    item_id: int,
    quantity: int = 10,
    receipt_url: str = "https://example.com/receipt/001.pdf",
) -> dict:
    """Helper: create a stock-in movement and return the response body."""
    resp = client.post(
        STOCK_IN_URL,
        json={
            "item_id": item_id,
            "quantity": quantity,
            "receipt_url": receipt_url,
        },
        headers=_auth_headers(pengadaan_token),
    )
    assert resp.status_code == 201, f"Expected 201, got {resp.status_code}: {resp.text}"
    return resp.json()


def _create_and_complete_request(
    client: TestClient,
    test_db: Session,
    pengadaan_token: str,
    sample_item: Item,
    username: str,
    quantity: int = 2,
) -> dict:
    """Helper: create a request, approve it, and complete it (creates stock-out movement)."""
    ruangan_token = _get_ruangan_token(test_db, username)

    # Create request
    create_resp = client.post(
        REQUESTS_URL,
        json={
            "item_id": sample_item.id,
            "quantity": quantity,
            "reason": "Kebutuhan operasional",
        },
        headers=_auth_headers(ruangan_token),
    )
    assert create_resp.status_code == 201
    request_id = create_resp.json()["id"]

    # Approve request
    approve_resp = client.patch(
        f"{REQUESTS_URL}/{request_id}/status",
        json={"status": "APPROVED"},
        headers=_auth_headers(pengadaan_token),
    )
    assert approve_resp.status_code == 200
    pin_code = approve_resp.json()["pin_code"]

    # Complete request (creates stock-out movement)
    complete_resp = client.post(
        f"{REQUESTS_URL}/{request_id}/complete",
        json={"pin_code": pin_code},
        headers=_auth_headers(pengadaan_token),
    )
    assert complete_resp.status_code == 200
    return complete_resp.json()


# ---------------------------------------------------------------------------
# Tests: GET /reports/stock-in
# ---------------------------------------------------------------------------


class TestStockInReport:
    def test_get_stock_in_report_returns_200(
        self,
        client: TestClient,
        pengadaan_token: str,
    ):
        """GET /reports/stock-in oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.get(
            f"{REPORTS_URL}/stock-in",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_stock_in_report_contains_created_movement(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-in harus mengembalikan movement stock-in yang baru dibuat."""
        # Create a stock-in movement first
        movement = _create_stock_in(client, pengadaan_token, sample_item.id, quantity=25)
        created_id = movement["id"]

        # Retrieve stock-in report
        response = client.get(
            f"{REPORTS_URL}/stock-in",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        ids = [m["id"] for m in movements]
        assert created_id in ids

    def test_get_stock_in_report_only_contains_in_movements(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-in hanya boleh mengembalikan movement bertipe IN."""
        # Create a stock-in movement
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=10)

        response = client.get(
            f"{REPORTS_URL}/stock-in",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        for movement in movements:
            assert movement["type"] == "IN"

    def test_get_stock_in_report_response_has_correct_fields(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Response stock-in report harus mengandung field yang benar."""
        _create_stock_in(
            client,
            pengadaan_token,
            sample_item.id,
            quantity=15,
            receipt_url="https://example.com/receipt/test.pdf",
        )

        response = client.get(
            f"{REPORTS_URL}/stock-in",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        assert len(movements) >= 1

        movement = movements[-1]
        assert "id" in movement
        assert "item_id" in movement
        assert "user_id" in movement
        assert "type" in movement
        assert "quantity" in movement
        assert "receipt_url" in movement
        assert "created_at" in movement
        assert movement["type"] == "IN"
        assert movement["item_id"] == sample_item.id
        assert movement["quantity"] == 15
        assert movement["receipt_url"] == "https://example.com/receipt/test.pdf"


# ---------------------------------------------------------------------------
# Tests: GET /reports/stock-out
# ---------------------------------------------------------------------------


class TestStockOutReport:
    def test_get_stock_out_report_returns_200(
        self,
        client: TestClient,
        pengadaan_token: str,
    ):
        """GET /reports/stock-out oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.get(
            f"{REPORTS_URL}/stock-out",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_stock_out_report_contains_completed_request_movement(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-out harus mengembalikan movement yang dibuat saat request COMPLETED."""
        # First add stock so we have enough to fulfill the request
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=50)

        # Complete a request (creates stock-out movement)
        _create_and_complete_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_stockout_test"
        )

        # Retrieve stock-out report
        response = client.get(
            f"{REPORTS_URL}/stock-out",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        assert len(movements) >= 1

    def test_get_stock_out_report_only_contains_out_movements(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-out hanya boleh mengembalikan movement bertipe OUT."""
        # Add stock first
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=50)

        # Complete a request to create a stock-out movement
        _create_and_complete_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_out_only_test"
        )

        response = client.get(
            f"{REPORTS_URL}/stock-out",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        for movement in movements:
            assert movement["type"] == "OUT"

    def test_get_stock_out_report_response_has_correct_fields(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Response stock-out report harus mengandung field yang benar."""
        # Add stock first
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=50)

        # Complete a request to create a stock-out movement
        _create_and_complete_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_out_fields_test"
        )

        response = client.get(
            f"{REPORTS_URL}/stock-out",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        assert len(movements) >= 1

        movement = movements[-1]
        assert "id" in movement
        assert "item_id" in movement
        assert "user_id" in movement
        assert "type" in movement
        assert "quantity" in movement
        assert "created_at" in movement
        assert movement["type"] == "OUT"


# ---------------------------------------------------------------------------
# Tests: GET /reports/requests
# ---------------------------------------------------------------------------


class TestRequestsReport:
    def test_get_requests_report_returns_200(
        self,
        client: TestClient,
        pengadaan_token: str,
    ):
        """GET /reports/requests oleh Pengadaan harus mengembalikan HTTP 200."""
        response = client.get(
            f"{REPORTS_URL}/requests",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_requests_report_filter_by_requested_status(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/requests?status=REQUESTED harus mengembalikan hanya request berstatus REQUESTED."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_filter_requested")

        # Create a request (default status = REQUESTED)
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 3,
                "reason": "Test filter REQUESTED",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        # Filter by REQUESTED status
        response = client.get(
            f"{REPORTS_URL}/requests",
            params={"status": "REQUESTED"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        requests = response.json()
        assert len(requests) >= 1
        for req in requests:
            assert req["status"] == "REQUESTED"

        # Verify our created request is in the list
        ids = [r["id"] for r in requests]
        assert request_id in ids

    def test_get_requests_report_filter_by_pending_status(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/requests?status=PENDING harus mengembalikan hanya request berstatus PENDING."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_filter_pending")

        # Create a request and update to PENDING
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 2,
                "reason": "Test filter PENDING",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        client.patch(
            f"{REQUESTS_URL}/{request_id}/status",
            json={"status": "PENDING"},
            headers=_auth_headers(pengadaan_token),
        )

        # Filter by PENDING status
        response = client.get(
            f"{REPORTS_URL}/requests",
            params={"status": "PENDING"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        requests = response.json()
        assert len(requests) >= 1
        for req in requests:
            assert req["status"] == "PENDING"

    def test_get_requests_report_filter_by_completed_status(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/requests?status=COMPLETED harus mengembalikan hanya request berstatus COMPLETED."""
        # Add stock first
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=50)

        # Complete a request
        completed = _create_and_complete_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_filter_completed"
        )
        completed_request_id = completed["id"]

        # Filter by COMPLETED status
        response = client.get(
            f"{REPORTS_URL}/requests",
            params={"status": "COMPLETED"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        requests = response.json()
        assert len(requests) >= 1
        for req in requests:
            assert req["status"] == "COMPLETED"

        ids = [r["id"] for r in requests]
        assert completed_request_id in ids

    def test_get_requests_report_without_filter_returns_all(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/requests tanpa filter harus mengembalikan semua request."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_no_filter")

        # Create a request with REQUESTED status
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Test no filter",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201

        # Get all requests without filter
        response = client.get(
            f"{REPORTS_URL}/requests",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        requests = response.json()
        assert len(requests) >= 1

    def test_get_requests_report_response_has_correct_fields(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """Response requests report harus mengandung field yang benar dan tidak mengandung pin_code."""
        ruangan_token = _get_ruangan_token(test_db, "ruangan_report_fields")

        client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 2,
                "reason": "Test report fields",
            },
            headers=_auth_headers(ruangan_token),
        )

        response = client.get(
            f"{REPORTS_URL}/requests",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        requests = response.json()
        assert len(requests) >= 1

        req = requests[-1]
        assert "id" in req
        assert "user_id" in req
        assert "quantity" in req
        assert "reason" in req
        assert "status" in req
        assert "created_at" in req
        assert "updated_at" in req
        # pin_code should NOT be exposed in reports
        assert "pin_code" not in req


# ---------------------------------------------------------------------------
# Tests: Filter tanggal
# ---------------------------------------------------------------------------


class TestDateFilter:
    def test_stock_in_report_date_filter_returns_matching_movements(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-in dengan filter tanggal harus mengembalikan movement dalam rentang tanggal."""
        from datetime import datetime, timezone, timedelta

        # Create a stock-in movement
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=30)

        # Use a wide date range that includes now
        now = datetime.now(timezone.utc)
        start = (now - timedelta(days=1)).isoformat()
        end = (now + timedelta(days=1)).isoformat()

        response = client.get(
            f"{REPORTS_URL}/stock-in",
            params={"start_date": start, "end_date": end},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        assert len(movements) >= 1
        for movement in movements:
            assert movement["type"] == "IN"

    def test_stock_in_report_date_filter_excludes_out_of_range(
        self,
        client: TestClient,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-in dengan filter tanggal di masa depan harus mengembalikan list kosong."""
        from datetime import datetime, timezone, timedelta

        # Create a stock-in movement (now)
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=10)

        # Use a date range in the far future
        future_start = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()
        future_end = (datetime.now(timezone.utc) + timedelta(days=366)).isoformat()

        response = client.get(
            f"{REPORTS_URL}/stock-in",
            params={"start_date": future_start, "end_date": future_end},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        assert len(movements) == 0

    def test_stock_out_report_date_filter_returns_matching_movements(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/stock-out dengan filter tanggal harus mengembalikan movement dalam rentang tanggal."""
        from datetime import datetime, timezone, timedelta

        # Add stock and complete a request to create stock-out movement
        _create_stock_in(client, pengadaan_token, sample_item.id, quantity=50)
        _create_and_complete_request(
            client, test_db, pengadaan_token, sample_item, "ruangan_date_filter_out"
        )

        now = datetime.now(timezone.utc)
        start = (now - timedelta(days=1)).isoformat()
        end = (now + timedelta(days=1)).isoformat()

        response = client.get(
            f"{REPORTS_URL}/stock-out",
            params={"start_date": start, "end_date": end},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        movements = response.json()
        assert len(movements) >= 1
        for movement in movements:
            assert movement["type"] == "OUT"

    def test_requests_report_date_filter_returns_matching_requests(
        self,
        client: TestClient,
        test_db: Session,
        pengadaan_token: str,
        sample_item: Item,
    ):
        """GET /reports/requests dengan filter tanggal harus mengembalikan request dalam rentang tanggal."""
        from datetime import datetime, timezone, timedelta

        ruangan_token = _get_ruangan_token(test_db, "ruangan_req_date_filter")

        # Create a request
        create_resp = client.post(
            REQUESTS_URL,
            json={
                "item_id": sample_item.id,
                "quantity": 1,
                "reason": "Test date filter requests",
            },
            headers=_auth_headers(ruangan_token),
        )
        assert create_resp.status_code == 201
        request_id = create_resp.json()["id"]

        now = datetime.now(timezone.utc)
        start = (now - timedelta(days=1)).isoformat()
        end = (now + timedelta(days=1)).isoformat()

        response = client.get(
            f"{REPORTS_URL}/requests",
            params={"start_date": start, "end_date": end},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 200
        requests = response.json()
        assert len(requests) >= 1
        ids = [r["id"] for r in requests]
        assert request_id in ids


# ---------------------------------------------------------------------------
# Tests: Akses kontrol Ruangan → HTTP 403
# ---------------------------------------------------------------------------


class TestRuanganAccessControl:
    def test_ruangan_cannot_access_stock_in_report_returns_403(
        self,
        client: TestClient,
        ruangan_token: str,
    ):
        """Ruangan tidak bisa akses GET /reports/stock-in → HTTP 403."""
        response = client.get(
            f"{REPORTS_URL}/stock-in",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_ruangan_cannot_access_stock_out_report_returns_403(
        self,
        client: TestClient,
        ruangan_token: str,
    ):
        """Ruangan tidak bisa akses GET /reports/stock-out → HTTP 403."""
        response = client.get(
            f"{REPORTS_URL}/stock-out",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_ruangan_cannot_access_requests_report_returns_403(
        self,
        client: TestClient,
        ruangan_token: str,
    ):
        """Ruangan tidak bisa akses GET /reports/requests → HTTP 403."""
        response = client.get(
            f"{REPORTS_URL}/requests",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_unauthenticated_cannot_access_stock_in_report_returns_401(
        self,
        client: TestClient,
    ):
        """Request tanpa token tidak bisa akses GET /reports/stock-in → HTTP 401."""
        response = client.get(f"{REPORTS_URL}/stock-in")

        assert response.status_code == 401

    def test_unauthenticated_cannot_access_requests_report_returns_401(
        self,
        client: TestClient,
    ):
        """Request tanpa token tidak bisa akses GET /reports/requests → HTTP 401."""
        response = client.get(f"{REPORTS_URL}/requests")

        assert response.status_code == 401
