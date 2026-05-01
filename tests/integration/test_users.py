"""
Integration tests for user management endpoints.

Tests cover:
- CRUD lengkap oleh Admin Central → semua berhasil
- Akses oleh Pengadaan → HTTP 403
- Akses oleh Ruangan → HTTP 403
- Buat user dengan username duplikat → HTTP 409
- Response tidak mengandung password_hash
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

USERS_URL = "/api/v1/users"


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _new_user_payload(username: str = "new_user_test") -> dict:
    return {
        "name": "Test User",
        "username": username,
        "password": "password123",
        "role": "ruangan",
    }


# ---------------------------------------------------------------------------
# Tests: CRUD lengkap oleh Admin Central
# ---------------------------------------------------------------------------


class TestAdminCentralCRUD:
    def test_create_user_returns_201(
        self, client: TestClient, admin_token: str
    ):
        """POST /users oleh Admin Central harus mengembalikan HTTP 201."""
        response = client.post(
            USERS_URL,
            json=_new_user_payload("create_test_user"),
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 201
        body = response.json()
        assert body["username"] == "create_test_user"
        assert body["role"] == "ruangan"
        assert "id" in body

    def test_create_user_response_excludes_password_hash(
        self, client: TestClient, admin_token: str
    ):
        """Response POST /users tidak boleh mengandung field password_hash."""
        response = client.post(
            USERS_URL,
            json=_new_user_payload("pw_hash_check_user"),
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 201
        body = response.json()
        assert "password_hash" not in body
        assert "password" not in body

    def test_get_all_users_returns_200(
        self, client: TestClient, admin_token: str
    ):
        """GET /users oleh Admin Central harus mengembalikan HTTP 200 dan list."""
        response = client.get(
            USERS_URL,
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_all_users_response_excludes_password_hash(
        self, client: TestClient, admin_token: str
    ):
        """Response GET /users tidak boleh mengandung field password_hash di item manapun."""
        # Create a user first so the list is non-empty
        client.post(
            USERS_URL,
            json=_new_user_payload("list_pw_check_user"),
            headers=_auth_headers(admin_token),
        )

        response = client.get(USERS_URL, headers=_auth_headers(admin_token))

        assert response.status_code == 200
        for user in response.json():
            assert "password_hash" not in user
            assert "password" not in user

    def test_get_user_by_id_returns_200(
        self, client: TestClient, admin_token: str
    ):
        """GET /users/{id} oleh Admin Central harus mengembalikan HTTP 200."""
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("get_by_id_user"),
            headers=_auth_headers(admin_token),
        )
        user_id = create_resp.json()["id"]

        response = client.get(
            f"{USERS_URL}/{user_id}",
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200
        assert response.json()["id"] == user_id

    def test_get_user_by_id_response_excludes_password_hash(
        self, client: TestClient, admin_token: str
    ):
        """Response GET /users/{id} tidak boleh mengandung field password_hash."""
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("get_id_pw_check_user"),
            headers=_auth_headers(admin_token),
        )
        user_id = create_resp.json()["id"]

        response = client.get(
            f"{USERS_URL}/{user_id}",
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200
        body = response.json()
        assert "password_hash" not in body
        assert "password" not in body

    def test_get_nonexistent_user_returns_404(
        self, client: TestClient, admin_token: str
    ):
        """GET /users/{id} dengan ID yang tidak ada harus mengembalikan HTTP 404."""
        response = client.get(
            f"{USERS_URL}/999999",
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 404

    def test_update_user_returns_200(
        self, client: TestClient, admin_token: str
    ):
        """PUT /users/{id} oleh Admin Central harus mengembalikan HTTP 200."""
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("update_test_user"),
            headers=_auth_headers(admin_token),
        )
        user_id = create_resp.json()["id"]

        response = client.put(
            f"{USERS_URL}/{user_id}",
            json={"name": "Updated Name"},
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Updated Name"

    def test_update_user_response_excludes_password_hash(
        self, client: TestClient, admin_token: str
    ):
        """Response PUT /users/{id} tidak boleh mengandung field password_hash."""
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("update_pw_check_user"),
            headers=_auth_headers(admin_token),
        )
        user_id = create_resp.json()["id"]

        response = client.put(
            f"{USERS_URL}/{user_id}",
            json={"name": "Another Name"},
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200
        body = response.json()
        assert "password_hash" not in body
        assert "password" not in body

    def test_delete_user_returns_200(
        self, client: TestClient, admin_token: str
    ):
        """DELETE /users/{id} oleh Admin Central harus mengembalikan HTTP 200."""
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("delete_test_user"),
            headers=_auth_headers(admin_token),
        )
        user_id = create_resp.json()["id"]

        response = client.delete(
            f"{USERS_URL}/{user_id}",
            headers=_auth_headers(admin_token),
        )

        assert response.status_code == 200

    def test_delete_user_then_get_returns_404(
        self, client: TestClient, admin_token: str
    ):
        """Setelah DELETE, GET /users/{id} harus mengembalikan HTTP 404."""
        create_resp = client.post(
            USERS_URL,
            json=_new_user_payload("delete_then_get_user"),
            headers=_auth_headers(admin_token),
        )
        user_id = create_resp.json()["id"]

        client.delete(
            f"{USERS_URL}/{user_id}",
            headers=_auth_headers(admin_token),
        )

        get_resp = client.get(
            f"{USERS_URL}/{user_id}",
            headers=_auth_headers(admin_token),
        )
        assert get_resp.status_code == 404


# ---------------------------------------------------------------------------
# Tests: akses oleh Pengadaan → HTTP 403
# ---------------------------------------------------------------------------


class TestPengadaanAccess:
    def test_create_user_by_pengadaan_returns_403(
        self, client: TestClient, pengadaan_token: str
    ):
        """POST /users oleh Pengadaan harus mengembalikan HTTP 403."""
        response = client.post(
            USERS_URL,
            json=_new_user_payload("pengadaan_create_user"),
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 403

    def test_get_all_users_by_pengadaan_returns_403(
        self, client: TestClient, pengadaan_token: str
    ):
        """GET /users oleh Pengadaan harus mengembalikan HTTP 403."""
        response = client.get(
            USERS_URL,
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 403

    def test_get_user_by_id_by_pengadaan_returns_403(
        self, client: TestClient, pengadaan_token: str
    ):
        """GET /users/{id} oleh Pengadaan harus mengembalikan HTTP 403."""
        response = client.get(
            f"{USERS_URL}/1",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 403

    def test_update_user_by_pengadaan_returns_403(
        self, client: TestClient, pengadaan_token: str
    ):
        """PUT /users/{id} oleh Pengadaan harus mengembalikan HTTP 403."""
        response = client.put(
            f"{USERS_URL}/1",
            json={"name": "Hacked Name"},
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 403

    def test_delete_user_by_pengadaan_returns_403(
        self, client: TestClient, pengadaan_token: str
    ):
        """DELETE /users/{id} oleh Pengadaan harus mengembalikan HTTP 403."""
        response = client.delete(
            f"{USERS_URL}/1",
            headers=_auth_headers(pengadaan_token),
        )

        assert response.status_code == 403


# ---------------------------------------------------------------------------
# Tests: akses oleh Ruangan → HTTP 403
# ---------------------------------------------------------------------------


class TestRuanganAccess:
    def test_create_user_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str
    ):
        """POST /users oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.post(
            USERS_URL,
            json=_new_user_payload("ruangan_create_user"),
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_get_all_users_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str
    ):
        """GET /users oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.get(
            USERS_URL,
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_get_user_by_id_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str
    ):
        """GET /users/{id} oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.get(
            f"{USERS_URL}/1",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_update_user_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str
    ):
        """PUT /users/{id} oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.put(
            f"{USERS_URL}/1",
            json={"name": "Hacked Name"},
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403

    def test_delete_user_by_ruangan_returns_403(
        self, client: TestClient, ruangan_token: str
    ):
        """DELETE /users/{id} oleh Ruangan harus mengembalikan HTTP 403."""
        response = client.delete(
            f"{USERS_URL}/1",
            headers=_auth_headers(ruangan_token),
        )

        assert response.status_code == 403


# ---------------------------------------------------------------------------
# Tests: username duplikat → HTTP 409
# ---------------------------------------------------------------------------


class TestDuplicateUsername:
    def test_create_duplicate_username_returns_409(
        self, client: TestClient, admin_token: str
    ):
        """POST /users dengan username yang sudah ada harus mengembalikan HTTP 409."""
        payload = _new_user_payload("duplicate_user")

        # Create the user for the first time
        first_resp = client.post(
            USERS_URL,
            json=payload,
            headers=_auth_headers(admin_token),
        )
        assert first_resp.status_code == 201

        # Attempt to create again with the same username
        second_resp = client.post(
            USERS_URL,
            json=payload,
            headers=_auth_headers(admin_token),
        )
        assert second_resp.status_code == 409
