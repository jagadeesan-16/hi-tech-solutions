"""Unit and security tests for Phase 5 guest workflows, state machines, and tracking."""

from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import AppError, ConflictError
from app.main import create_app
from app.modules.auth.deps import get_db_session
from app.modules.services.service import (
    CCTV_TRANSITIONS,
    ORDER_TRANSITIONS,
    REPAIR_TRANSITIONS,
    normalize_phone,
    phones_match,
    update_guest_order_status,
    validate_transition,
    verify_guest_order_payment,
)


def _client_with_mock_db() -> httpx.AsyncClient:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _override_db
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver")


def test_normalize_and_match_indian_phones() -> None:
    assert normalize_phone("+91 98765-43210") == "9876543210"
    assert phones_match("9876543210", "+91 98765 43210") is True
    assert phones_match("9876543210", "9876543211") is False
    with pytest.raises(AppError):
        normalize_phone("12345")


def test_state_machines_block_invalid_transitions() -> None:
    validate_transition(REPAIR_TRANSITIONS, "SUBMITTED", "REVIEWING")
    validate_transition(REPAIR_TRANSITIONS, "IN_PROGRESS", "READY_FOR_PICKUP")
    with pytest.raises(ConflictError):
        validate_transition(REPAIR_TRANSITIONS, "SUBMITTED", "COMPLETED")
    with pytest.raises(ConflictError):
        validate_transition(REPAIR_TRANSITIONS, "COMPLETED", "IN_PROGRESS")

    validate_transition(ORDER_TRANSITIONS, "PENDING", "CONFIRMED")
    with pytest.raises(ConflictError):
        validate_transition(ORDER_TRANSITIONS, "PENDING", "COMPLETED")
    with pytest.raises(ConflictError):
        validate_transition(ORDER_TRANSITIONS, "SHIPPED", "CANCELLED")

    validate_transition(CCTV_TRANSITIONS, "INQUIRY", "SITE_VISIT")
    with pytest.raises(ConflictError):
        validate_transition(CCTV_TRANSITIONS, "DECLINED", "ACCEPTED")


async def test_guest_submissions_require_explicit_confirmation() -> None:
    async with _client_with_mock_db() as client:
        unconfirmed_repair = await client.post(
            "/api/v1/repairs",
            json={
                "device_type": "MOBILE",
                "brand": "Samsung",
                "model": "Galaxy A55",
                "issue_description": "Screen cracked after accidental drop.",
                "customer_name": "Test Customer",
                "customer_phone": "9876543210",
                "confirmed": False,
            },
        )
        assert unconfirmed_repair.status_code == 422

        unconfirmed_order = await client.post(
            "/api/v1/orders/guest",
            json={
                "product_id": str(uuid4()),
                "quantity": 1,
                "customer_name": "Test Customer",
                "customer_phone": "9876543210",
                "delivery_address": "123 Main Street, Chennai",
                "confirmed": False,
            },
        )
        assert unconfirmed_order.status_code == 422


async def test_guest_order_rejects_client_supplied_total_price() -> None:
    async with _client_with_mock_db() as client:
        response = await client.post(
            "/api/v1/orders/guest",
            json={
                "product_id": str(uuid4()),
                "quantity": 2,
                "total_paise": 100,  # attempted price tampering
                "customer_name": "Test Customer",
                "customer_phone": "9876543210",
                "delivery_address": "123 Main Street, Chennai",
                "confirmed": True,
            },
        )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_staff_operations_require_authentication(async_client: httpx.AsyncClient) -> None:
    assert (await async_client.get("/api/v1/staff/repairs")).status_code == 401
    assert (await async_client.get("/api/v1/staff/cctv-requests")).status_code == 401
    assert (await async_client.get("/api/v1/staff/orders")).status_code == 401


async def test_cancel_guest_order_releases_reserved_stock() -> None:
    product_id = uuid4()
    order = SimpleNamespace(
        id=uuid4(),
        order_no="HT-ORD-TEST1234",
        product_id=product_id,
        quantity=3,
        status="PENDING",
    )
    product = SimpleNamespace(
        id=product_id,
        track_inventory=True,
        stock_quantity=10,
        reserved_quantity=3,
    )
    db = AsyncMock()
    db.add = MagicMock()
    order_res = MagicMock()
    order_res.scalar_one_or_none.return_value = order
    prod_res = MagicMock()
    prod_res.scalar_one_or_none.return_value = product
    db.execute.side_effect = [order_res, prod_res]

    updated = await update_guest_order_status(db, order_id=order.id, new_status="CANCELLED", actor_id=uuid4())
    assert updated.status == "CANCELLED"
    assert product.reserved_quantity == 0
    assert db.add.call_count >= 2  # InventoryMovement + AuditLog


async def test_verify_payment_blocks_cancelled_order_and_duplicate_utr() -> None:
    cancelled = SimpleNamespace(
        id=uuid4(),
        order_no="HT-ORD-CANC1234",
        status="CANCELLED",
        payment_status="PENDING_VERIFICATION",
        gpay_utr=None,
        payment_verified_at=None,
        payment_verified_by=None,
    )
    db = AsyncMock()
    db.add = MagicMock()
    res = MagicMock()
    res.scalar_one_or_none.return_value = cancelled
    db.execute.return_value = res

    with pytest.raises(ConflictError, match="cancelled order"):
        await verify_guest_order_payment(
            db,
            order_id=cancelled.id,
            payment_status="VERIFIED",
            gpay_utr="123456789012",
            actor_id=uuid4(),
        )

    active = SimpleNamespace(
        id=uuid4(),
        order_no="HT-ORD-ACTV1234",
        status="CONFIRMED",
        payment_status="PENDING_VERIFICATION",
        gpay_utr=None,
        payment_verified_at=None,
        payment_verified_by=None,
    )
    res_order = MagicMock()
    res_order.scalar_one_or_none.return_value = active
    res_dup = MagicMock()
    res_dup.scalar_one_or_none.return_value = uuid4()
    db.execute.side_effect = [res_order, res_dup]

    with pytest.raises(ConflictError, match="already linked"):
        await verify_guest_order_payment(
            db,
            order_id=active.id,
            payment_status="VERIFIED",
            gpay_utr="DUPUTR123456",
            actor_id=uuid4(),
        )


async def test_batch_guest_order_rejects_tampering_and_empty_items() -> None:
    async with _client_with_mock_db() as client:
        pid = str(uuid4())
        # Empty items rejected
        r_empty = await client.post(
            "/api/v1/orders/guest/batch",
            json={
                "items": [],
                "customer_name": "Test Customer",
                "customer_phone": "9876543210",
                "delivery_address": "123 Main Street, Tiruvannamalai",
                "confirmed": True,
            },
        )
        assert r_empty.status_code == 422

        # Client-supplied total_paise rejected (extra="forbid")
        r_tamper = await client.post(
            "/api/v1/orders/guest/batch",
            json={
                "items": [{"product_id": pid, "quantity": 2}],
                "total_paise": 100,
                "customer_name": "Test Customer",
                "customer_phone": "9876543210",
                "delivery_address": "123 Main Street, Tiruvannamalai",
                "confirmed": True,
            },
        )
        assert r_tamper.status_code == 422

        # Unconfirmed rejected
        r_unconf = await client.post(
            "/api/v1/orders/guest/batch",
            json={
                "items": [{"product_id": pid, "quantity": 1}],
                "customer_name": "Test Customer",
                "customer_phone": "9876543210",
                "delivery_address": "123 Main Street, Tiruvannamalai",
                "confirmed": False,
            },
        )
        assert r_unconf.status_code == 422
