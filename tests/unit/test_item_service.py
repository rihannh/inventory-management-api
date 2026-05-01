"""
Unit tests for app/services/item_service.py

Covers stok_tersedia calculation in ItemService.get_item_with_available_stock:
- stok_tersedia == stok_fisik when there are no APPROVED requests
- stok_tersedia == stok_fisik - total_approved_qty when APPROVED requests exist
- stok_tersedia is never negative (minimum 0)
- COMPLETED requests do not affect stok_tersedia calculation
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.services.item_service import ItemService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_item(item_id: int = 1, name: str = "Kertas A4", unit: str = "rim", stock: int = 100):
    """Build a minimal item-like object that mimics the Item ORM model.

    Uses SimpleNamespace so we avoid triggering SQLAlchemy mapper init.
    The __table__.columns attribute is mocked to support the dict-building
    logic inside get_item_with_available_stock.
    """
    item = SimpleNamespace(
        id=item_id,
        name=name,
        unit=unit,
        stock=stock,
    )

    # Mock __table__.columns so the service can iterate over column names
    col_id = SimpleNamespace(name="id")
    col_name = SimpleNamespace(name="name")
    col_unit = SimpleNamespace(name="unit")
    col_stock = SimpleNamespace(name="stock")
    item.__table__ = SimpleNamespace(columns=[col_id, col_name, col_unit, col_stock])

    return item


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def service() -> ItemService:
    return ItemService()


@pytest.fixture()
def mock_db() -> MagicMock:
    return MagicMock()


# ---------------------------------------------------------------------------
# stok_tersedia = stok_fisik when no APPROVED requests
# ---------------------------------------------------------------------------


def test_stok_tersedia_equals_stok_fisik_when_no_approved_requests(
    service, mock_db, monkeypatch
):
    """stok_tersedia must equal stok_fisik when approved_qty is 0."""
    item = _make_item(stock=50)

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo, "get_approved_quantity_by_item", lambda db, iid: 0
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 50
    assert result["stok_tersedia"] == item.stock


def test_stok_tersedia_equals_stok_fisik_when_only_pending_requests(
    service, mock_db, monkeypatch
):
    """PENDING requests must not reduce stok_tersedia (approved_qty stays 0)."""
    item = _make_item(stock=30)

    # Repository returns 0 because only APPROVED status is counted
    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo, "get_approved_quantity_by_item", lambda db, iid: 0
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 30


# ---------------------------------------------------------------------------
# stok_tersedia = stok_fisik - total_approved_qty when APPROVED requests exist
# ---------------------------------------------------------------------------


def test_stok_tersedia_reduced_by_approved_qty(service, mock_db, monkeypatch):
    """stok_tersedia must equal stok_fisik - approved_qty when APPROVED requests exist."""
    item = _make_item(stock=100)
    approved_qty = 30

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo,
        "get_approved_quantity_by_item",
        lambda db, iid: approved_qty,
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 70  # 100 - 30


def test_stok_tersedia_multiple_approved_requests_summed(service, mock_db, monkeypatch):
    """Total approved qty from multiple requests is summed before subtracting."""
    item = _make_item(stock=80)
    # Simulates two APPROVED requests: qty=20 + qty=15 = 35
    approved_qty = 35

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo,
        "get_approved_quantity_by_item",
        lambda db, iid: approved_qty,
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 45  # 80 - 35


# ---------------------------------------------------------------------------
# stok_tersedia is never negative (minimum 0)
# ---------------------------------------------------------------------------


def test_stok_tersedia_never_negative_when_approved_exceeds_stock(
    service, mock_db, monkeypatch
):
    """stok_tersedia must be 0 (not negative) when approved_qty > stok_fisik."""
    item = _make_item(stock=10)
    approved_qty = 50  # exceeds physical stock

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo,
        "get_approved_quantity_by_item",
        lambda db, iid: approved_qty,
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 0
    assert result["stok_tersedia"] >= 0


def test_stok_tersedia_never_negative_when_approved_equals_stock(
    service, mock_db, monkeypatch
):
    """stok_tersedia must be exactly 0 when approved_qty == stok_fisik."""
    item = _make_item(stock=25)
    approved_qty = 25

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo,
        "get_approved_quantity_by_item",
        lambda db, iid: approved_qty,
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 0


def test_stok_tersedia_zero_stock_no_approved(service, mock_db, monkeypatch):
    """stok_tersedia is 0 when stok_fisik is 0 and no APPROVED requests."""
    item = _make_item(stock=0)

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo, "get_approved_quantity_by_item", lambda db, iid: 0
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 0


# ---------------------------------------------------------------------------
# COMPLETED requests do not affect stok_tersedia
# ---------------------------------------------------------------------------


def test_completed_requests_do_not_affect_stok_tersedia(service, mock_db, monkeypatch):
    """COMPLETED requests must not reduce stok_tersedia.

    The repository's get_approved_quantity_by_item only counts APPROVED status,
    so COMPLETED requests return 0 from the repository.
    """
    item = _make_item(stock=60)
    # Repository returns 0 because COMPLETED requests are excluded
    approved_qty = 0

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo,
        "get_approved_quantity_by_item",
        lambda db, iid: approved_qty,
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 60  # unchanged by COMPLETED requests


def test_completed_requests_ignored_while_approved_requests_counted(
    service, mock_db, monkeypatch
):
    """Only APPROVED requests reduce stok_tersedia; COMPLETED ones are ignored."""
    item = _make_item(stock=100)
    # Simulates: 1 APPROVED request (qty=20), 1 COMPLETED request (qty=50)
    # Only the APPROVED qty=20 is returned by the repository
    approved_qty = 20

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo,
        "get_approved_quantity_by_item",
        lambda db, iid: approved_qty,
    )

    result = service.get_item_with_available_stock(mock_db, item.id)

    assert result["stok_tersedia"] == 80  # 100 - 20 (COMPLETED qty=50 ignored)


# ---------------------------------------------------------------------------
# Item not found
# ---------------------------------------------------------------------------


def test_get_item_with_available_stock_not_found_raises_404(
    service, mock_db, monkeypatch
):
    """Non-existent item_id must raise HTTP 404."""
    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: None)

    with pytest.raises(HTTPException) as exc_info:
        service.get_item_with_available_stock(mock_db, 999)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Item not found"


# ---------------------------------------------------------------------------
# Result dict contains expected fields
# ---------------------------------------------------------------------------


def test_result_dict_contains_stok_tersedia_and_item_fields(
    service, mock_db, monkeypatch
):
    """Returned dict must include stok_tersedia alongside standard item fields."""
    item = _make_item(item_id=5, name="Pulpen", unit="pcs", stock=200)

    monkeypatch.setattr(service._item_repo, "get_by_id", lambda db, iid: item)
    monkeypatch.setattr(
        service._request_repo, "get_approved_quantity_by_item", lambda db, iid: 10
    )

    result = service.get_item_with_available_stock(mock_db, 5)

    assert "stok_tersedia" in result
    assert result["id"] == 5
    assert result["name"] == "Pulpen"
    assert result["unit"] == "pcs"
    assert result["stock"] == 200
    assert result["stok_tersedia"] == 190  # 200 - 10
