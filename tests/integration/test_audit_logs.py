"""
Integration tests for audit log endpoints and audit log creation.

Tests cover:
- Setiap operasi mutasi menghasilkan audit log
- Audit log tidak tersimpan jika transaksi utama gagal (rollback)
- Admin Central bisa akses GET /audit-logs → HTTP 200
- Pengadaan tidak bisa akses GET /audit-logs → HTTP 403
- Filter audit log berdasarkan user_id, action, dan tanggal
"""

from datetime import datetime, timezone, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.item import Item

AUDIT_LOGS_URL = "/api/v1/audit-logs"
USERS_URL = "/api/v1/users"
ITEMS_URL = "/api/v1/items"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _new_user_payload(username: str) -> dict:
    return {
        "name": "Test User",
        "username": username,
        "password": "password123",
        "role": "ruangan",
    }


def _new_item_payload(name: str = "Pulpen Test", unit: str = "pcs", stock: int = 50) -> dict:
    return {"name": name, "unit": unit, "stock": stock}


# ---------------------------------------------------------------------------
# Tests: akses endpoint GET /audit-logs
# ---------------------------------------------------------------------------


class TestAuditLogsAccess:
    def test_admin_can_access_audit_logs_returns_200(
        self, client: TestClient, admin_token: str
    ):
        """Admin Central bisa akses GET /audit-logs → HTTP 200."""
        response = client.get(
            AUDIT_LOGS_URL,
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_pengadaan_cannot_access_audit_logs_returns_403(
        self, client: TestClient, pengadaan_token: str
    ):
        """Pengadaan tidak bisa akses GET /audit-logs → HTTP 403."""
        response = client.get(
            AUDIT_LOGS_URL,
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 403

    def test_unauthenticated_cannot_access_audit_logs_returns_401(
        self, client: TestClient
    ):
        """Request tanpa token tidak bisa akses GET /audit-logs → HTTP 401."""
        response = client.get(AUDIT_LOGS_URL)

        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Tests: operasi mutasi menghasilkan audit log
# ---------------------------------------------------------------------------


class TestMutationCreatesAuditLog:
    def test_create_user_generates_audit_log(
        self, client: TestClient, admin_token: str
    ):
        """POST /users harus menghasilkan audit log dengan action USER_CREATED."""
        # Get baseline count
        before = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        before_count = len(before)

        # Perform mutation
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("audit_create_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        # Verify audit log was created
        after = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after) == before_count + 1

        actions = [log["action"] for log in after]
        assert "USER_CREATED" in actions

    def test_update_user_generates_audit_log(
        self, client: TestClient, admin_token: str
    ):
        """PUT /users/{id} harus menghasilkan audit log dengan action USER_UPDATED."""
        # Create a user first
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("audit_update_user"),
            headers=_auth_headers(admin_token),
        )
        assert create_resp.status_code == 201
        user_id = create_resp.json()["id"]

        before = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        before_count = len(before)

        # Perform update
        resp = client.put(
            f"{USERS_URL}/{user_id}",
            json={"name": "Updated Name"},
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 200

        after = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after) == before_count + 1

        actions = [log["action"] for log in after]
        assert "USER_UPDATED" in actions

    def test_delete_user_generates_audit_log(
        self, client: TestClient, admin_token: str
    ):
        """DELETE /users/{id} harus menghasilkan audit log dengan action USER_DELETED."""
        # Create a user first
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("audit_delete_user"),
            headers=_auth_headers(admin_token),
        )
        assert create_resp.status_code == 201
        user_id = create_resp.json()["id"]

        before = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        before_count = len(before)

        # Perform delete
        resp = client.delete(
            f"{USERS_URL}/{user_id}",
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 200

        after = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after) == before_count + 1

        actions = [log["action"] for log in after]
        assert "USER_DELETED" in actions

    def test_create_item_generates_audit_log(
        self, client: TestClient, admin_token: str, pengadaan_token: str
    ):
        """POST /items harus menghasilkan audit log dengan action ITEM_CREATED."""
        before = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        before_count = len(before)

        resp = client.post(
            ITEMS_URL,
            json=_new_item_payload("Audit Item Test"),
            headers=_auth_headers(pengadaan_token),
        )
        assert resp.status_code == 201

        after = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after) == before_count + 1

        actions = [log["action"] for log in after]
        assert "ITEM_CREATED" in actions

    def test_update_item_generates_audit_log(
        self, client: TestClient, admin_token: str, pengadaan_token: str, sample_item: Item
    ):
        """PUT /items/{id} harus menghasilkan audit log dengan action ITEM_UPDATED."""
        before = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        before_count = len(before)

        resp = client.put(
            f"{ITEMS_URL}/{sample_item.id}",
            json={"name": "Updated Item Name"},
            headers=_auth_headers(pengadaan_token),
        )
        assert resp.status_code == 200

        after = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after) == before_count + 1

        actions = [log["action"] for log in after]
        assert "ITEM_UPDATED" in actions

    def test_delete_item_generates_audit_log(
        self, client: TestClient, admin_token: str, pengadaan_token: str, sample_item: Item
    ):
        """DELETE /items/{id} harus menghasilkan audit log dengan action ITEM_DELETED."""
        before = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        before_count = len(before)

        resp = client.delete(
            f"{ITEMS_URL}/{sample_item.id}",
            headers=_auth_headers(pengadaan_token),
        )
        assert resp.status_code == 200

        after = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after) == before_count + 1

        actions = [log["action"] for log in after]
        assert "ITEM_DELETED" in actions


# ---------------------------------------------------------------------------
# Tests: audit log tidak tersimpan jika transaksi utama gagal (rollback)
# ---------------------------------------------------------------------------


class TestAuditLogRollback:
    def test_failed_create_user_duplicate_username_no_audit_log(
        self, client: TestClient, admin_token: str
    ):
        """Audit log tidak tersimpan jika create user gagal karena username duplikat."""
        # Create the first user successfully
        first_resp = client.post(
            USERS_URL,
            json=_new_user_payload("duplicate_audit_user"),
            headers=_auth_headers(admin_token),
        )
        assert first_resp.status_code == 201

        # Get audit log count after first successful creation
        after_first = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        count_after_first = len(after_first)

        # Attempt to create a user with the same username → should fail with 409
        second_resp = client.post(
            USERS_URL,
            json=_new_user_payload("duplicate_audit_user"),
            headers=_auth_headers(admin_token),
        )
        assert second_resp.status_code == 409

        # Audit log count should NOT have increased
        after_failed = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(after_failed) == count_after_first, (
            "Audit log tidak boleh bertambah ketika operasi gagal (rollback)"
        )


# ---------------------------------------------------------------------------
# Tests: filter audit log
# ---------------------------------------------------------------------------


class TestAuditLogFilters:
    def test_filter_by_user_id(
        self, client: TestClient, admin_token: str, test_db: Session
    ):
        """Filter audit log berdasarkan user_id harus mengembalikan log milik user tersebut."""
        from app.core.security import hash_password, create_access_token
        from app.models.user import User, UserRole

        # Create a second admin user to generate audit logs under a different user_id
        second_admin = User(
            name="Second Admin",
            username="second_admin_filter",
            password_hash=hash_password("password123"),
            role=UserRole.ADMIN_CENTRAL,
            is_active=True,
        )
        test_db.add(second_admin)
        test_db.commit()
        test_db.refresh(second_admin)
        second_admin_token = create_access_token(
            {"user_id": second_admin.id, "role": second_admin.role.value}
        )

        # Second admin creates a user → generates audit log under second_admin.id
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_by_uid_target"),
            headers=_auth_headers(second_admin_token),
        )
        assert resp.status_code == 201

        # Filter by second_admin's user_id
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"user_id": second_admin.id},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1
        for log in filtered:
            assert log["user_id"] == second_admin.id

    def test_filter_by_action(
        self, client: TestClient, admin_token: str
    ):
        """Filter audit log berdasarkan action harus mengembalikan log dengan action tersebut."""
        # Create a user to generate USER_CREATED log
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_by_action_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        # Filter by action=USER_CREATED
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"action": "USER_CREATED"},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1
        for log in filtered:
            assert "USER_CREATED" in log["action"].upper()

    def test_filter_by_action_partial_match(
        self, client: TestClient, admin_token: str
    ):
        """Filter action mendukung partial match (case-insensitive)."""
        # Create a user to generate USER_CREATED log
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_partial_action_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        # Filter by partial action string "USER"
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"action": "USER"},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1
        for log in filtered:
            assert "USER" in log["action"].upper()

    def test_filter_by_start_date(
        self, client: TestClient, admin_token: str
    ):
        """Filter audit log berdasarkan start_date harus mengembalikan log setelah tanggal tersebut."""
        # Create a user to generate a log entry
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_start_date_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        # Use a start_date in the past (1 hour ago) — should include the log we just created
        start_date = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"start_date": start_date},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1

    def test_filter_by_start_date_excludes_old_entries(
        self, client: TestClient, admin_token: str
    ):
        """Filter start_date di masa depan harus mengembalikan list kosong."""
        # Use a start_date far in the future
        future_date = (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"start_date": future_date},
            headers=_auth_headers(admin_token),
        ).json()

        assert filtered == []

    def test_filter_by_end_date(
        self, client: TestClient, admin_token: str
    ):
        """Filter audit log berdasarkan end_date harus mengembalikan log sebelum tanggal tersebut."""
        # Create a user to generate a log entry
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_end_date_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        # Use an end_date in the future — should include the log we just created
        end_date = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"end_date": end_date},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1

    def test_filter_by_end_date_excludes_future_entries(
        self, client: TestClient, admin_token: str
    ):
        """Filter end_date di masa lalu harus mengembalikan list kosong."""
        # Create a user to generate a log entry
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_end_past_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        # Use an end_date far in the past
        past_date = (datetime.now(timezone.utc) - timedelta(days=365)).isoformat()
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"end_date": past_date},
            headers=_auth_headers(admin_token),
        ).json()

        assert filtered == []

    def test_filter_by_date_range(
        self, client: TestClient, admin_token: str
    ):
        """Filter kombinasi start_date dan end_date harus mengembalikan log dalam rentang tersebut."""
        # Create a user to generate a log entry
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("filter_date_range_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        start_date = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        end_date = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()

        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"start_date": start_date, "end_date": end_date},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1
        for log in filtered:
            log_time = datetime.fromisoformat(log["created_at"])
            # Normalize to UTC for comparison
            if log_time.tzinfo is None:
                log_time = log_time.replace(tzinfo=timezone.utc)
            start = datetime.fromisoformat(start_date)
            end = datetime.fromisoformat(end_date)
            assert start <= log_time <= end

    def test_filter_combined_user_id_and_action(
        self, client: TestClient, admin_token: str, test_db: Session
    ):
        """Filter kombinasi user_id dan action harus mengembalikan log yang sesuai keduanya."""
        from app.core.security import hash_password, create_access_token
        from app.models.user import User, UserRole

        # Create a dedicated admin user
        combo_admin = User(
            name="Combo Admin",
            username="combo_admin_filter",
            password_hash=hash_password("password123"),
            role=UserRole.ADMIN_CENTRAL,
            is_active=True,
        )
        test_db.add(combo_admin)
        test_db.commit()
        test_db.refresh(combo_admin)
        combo_admin_token = create_access_token(
            {"user_id": combo_admin.id, "role": combo_admin.role.value}
        )

        # This admin creates a user → USER_CREATED log under combo_admin.id
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("combo_filter_target"),
            headers=_auth_headers(combo_admin_token),
        )
        assert resp.status_code == 201

        # Filter by both user_id and action
        filtered = client.get(
            AUDIT_LOGS_URL,
            params={"user_id": combo_admin.id, "action": "USER_CREATED"},
            headers=_auth_headers(admin_token),
        ).json()

        assert len(filtered) >= 1
        for log in filtered:
            assert log["user_id"] == combo_admin.id
            assert "USER_CREATED" in log["action"].upper()

    def test_audit_log_response_schema(
        self, client: TestClient, admin_token: str
    ):
        """Response audit log harus mengandung field id, user_id, action, description, created_at."""
        # Create a user to ensure at least one log exists
        resp = client.post(
            USERS_URL,
            json=_new_user_payload("schema_check_user"),
            headers=_auth_headers(admin_token),
        )
        assert resp.status_code == 201

        logs = client.get(AUDIT_LOGS_URL, headers=_auth_headers(admin_token)).json()
        assert len(logs) >= 1

        log = logs[0]
        assert "id" in log
        assert "user_id" in log
        assert "action" in log
        assert "description" in log
        assert "created_at" in log
