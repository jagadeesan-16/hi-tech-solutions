"""Concurrent multi-user (5+ users) race, deadlock, idempotency, and conflict tests."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import httpx
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.errors import ConflictError
from app.main import create_app
from app.modules.auth.deps import get_db_session
from app.modules.services.models import GuestOrder
from app.modules.services.schemas import (
    GuestOrderBatchCreateRequest,
    GuestOrderBatchItem,
    GuestOrderCreateRequest,
)
from app.modules.services.service import (
    create_guest_order,
    create_guest_order_batch,
    update_guest_order_status,
)


class _LockedRowStore:
    """In-memory transactional store simulating Postgres SELECT ... FOR UPDATE row locks."""

    def __init__(self, products: dict[UUID, SimpleNamespace]) -> None:
        self.products = products
        self.orders: dict[UUID, GuestOrder] = {}
        self.movements: list[object] = []
        self.locks: dict[UUID, asyncio.Lock] = {pid: asyncio.Lock() for pid in products}
        self.order_locks: dict[UUID, asyncio.Lock] = {}
        self.lock_acquisition_trace: list[list[UUID]] = []


class _FakeTransactionalSession:
    def __init__(self, store: _LockedRowStore) -> None:
        self._store = store
        self._held_locks: list[asyncio.Lock] = []
        self._pending_orders: list[GuestOrder] = []
        self._pending_movements: list[object] = []
        self._pending_reserved_deltas: dict[UUID, int] = {}
        self._pending_order_status: dict[UUID, str] = {}
        self._snapshot_reserved: dict[UUID, int] = {}
        self._snapshot_status: dict[UUID, str] = {}
        self._my_trace: list[UUID] = []

    def add(self, obj: object) -> None:
        if isinstance(obj, GuestOrder):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            now = datetime.now(UTC)
            obj.created_at = getattr(obj, "created_at", now) or now
            obj.updated_at = getattr(obj, "updated_at", now) or now
            self._pending_orders.append(obj)
        else:
            self._pending_movements.append(obj)

    async def execute(self, stmt: object) -> MagicMock:
        compiled = str(stmt)
        params = stmt.compile().params if hasattr(stmt, "compile") else {}  # type: ignore[attr-defined]
        res = MagicMock()

        if "FROM products" in compiled:
            ids: list[UUID] = []
            for _key, val in params.items():
                if isinstance(val, UUID):
                    ids.append(val)
                elif isinstance(val, (list, tuple)):
                    ids.extend(v for v in val if isinstance(v, UUID))
            # Respect SQL ORDER BY products.id ASC ordering when locking multiple rows.
            if "ORDER BY products.id ASC" in compiled:
                ids = sorted(set(ids), key=str)
            else:
                ids = list(dict.fromkeys(ids))

            if "FOR UPDATE" in compiled:
                self._my_trace.extend(ids)
                for pid in ids:
                    if pid in self._store.locks:
                        lk = self._store.locks[pid]
                        if lk not in self._held_locks:
                            await lk.acquire()
                            self._held_locks.append(lk)
                            self._snapshot_reserved[pid] = self._store.products[pid].reserved_quantity

            found = [self._store.products[pid] for pid in ids if pid in self._store.products]
            # Yield control to force real coroutine interleaving between lock & commit.
            await asyncio.sleep(0.01)
            res.scalar_one_or_none.return_value = found[0] if found else None
            res.scalars.return_value.all.return_value = found
            return res

        if "FROM guest_orders" in compiled:
            if "FOR UPDATE" in compiled:
                for val in params.values():
                    if isinstance(val, UUID) and val in self._store.orders:
                        lk = self._store.order_locks.setdefault(val, asyncio.Lock())
                        if lk not in self._held_locks:
                            await lk.acquire()
                            self._held_locks.append(lk)
                            self._snapshot_status[val] = self._store.orders[val].status
                        await asyncio.sleep(0.01)
                        res.scalar_one_or_none.return_value = self._store.orders[val]
                        return res

            # Idempotency LIKE lookup
            if "LIKE" in compiled:
                like_val = next((v for v in params.values() if isinstance(v, str) and "%" in v), "")
                prefix = like_val[:-1] if like_val.endswith("%") else like_val
                if "idempotency_key LIKE" in compiled:
                    matches = [
                        o
                        for o in self._store.orders.values()
                        if o.idempotency_key is not None and o.idempotency_key.startswith(prefix)
                    ]
                else:
                    matches = [o for o in self._store.orders.values() if o.order_no.startswith(prefix)]
                matches.sort(key=lambda o: o.order_no)
                res.scalars.return_value.all.return_value = matches
                return res

            # Exact idempotency_key or order_no match
            str_vals = [v for v in params.values() if isinstance(v, str)]
            for o in self._store.orders.values():
                if o.idempotency_key in str_vals or o.order_no in str_vals:
                    res.scalar_one_or_none.return_value = o
                    return res
            res.scalar_one_or_none.return_value = None
            res.scalars.return_value.all.return_value = []
            return res

        res.scalar_one_or_none.return_value = None
        res.scalars.return_value.all.return_value = []
        return res

    async def flush(self) -> None:
        return None

    async def refresh(self, _obj: object) -> None:
        return None

    async def commit(self) -> None:
        existing_keys = {o.idempotency_key for o in self._store.orders.values() if o.idempotency_key is not None}
        for order in self._pending_orders:
            if order.idempotency_key is not None and order.idempotency_key in existing_keys:
                raise IntegrityError("duplicate idempotency_key", {}, Exception("unique violation"))
            if order.idempotency_key is not None:
                existing_keys.add(order.idempotency_key)
        for order in self._pending_orders:
            self._store.orders[order.id] = order
            self._store.order_locks.setdefault(order.id, asyncio.Lock())
        self._store.movements.extend(self._pending_movements)
        if self._my_trace:
            self._store.lock_acquisition_trace.append(list(self._my_trace))
        self._release_locks()
        self._clear_pending()

    async def rollback(self) -> None:
        for pid, old_reserved in self._snapshot_reserved.items():
            self._store.products[pid].reserved_quantity = old_reserved
        for oid, old_status in self._snapshot_status.items():
            self._store.orders[oid].status = old_status
        self._release_locks()
        self._clear_pending()

    def _release_locks(self) -> None:
        for lk in reversed(self._held_locks):
            if lk.locked():
                lk.release()
        self._held_locks.clear()

    def _clear_pending(self) -> None:
        self._pending_orders.clear()
        self._pending_movements.clear()
        self._snapshot_reserved.clear()
        self._snapshot_status.clear()
        self._my_trace.clear()


async def test_five_simultaneous_users_cannot_oversell_last_two_units() -> None:
    """5 real concurrent users (single + batch mixed) race for 2 units -> max 2 succeed, 3 get 409."""
    pid = uuid4()
    product = SimpleNamespace(
        id=pid,
        name="OnePlus SUPERVOOC Cable",
        sku="OP-CABLE-1",
        price_paise=39900,
        stock_quantity=2,
        reserved_quantity=0,
        track_inventory=True,
        is_published=True,
        is_archived=False,
    )
    store = _LockedRowStore({pid: product})

    async def _user_single(idx: int) -> str:
        session = _FakeTransactionalSession(store)
        try:
            _order, created = await create_guest_order(
                session,  # type: ignore[arg-type]
                GuestOrderCreateRequest(
                    product_id=pid,
                    quantity=1,
                    customer_name=f"Customer {idx}",
                    customer_phone=f"987654321{idx}",
                    customer_email=f"user{idx}@example.com",
                    delivery_address="12 Main Road, Mangalam 606752",
                    idempotency_key=f"single-user-{idx}-key",
                    confirmed=True,
                ),
            )
            return "OK" if created else "REPLAY"
        except ConflictError:
            await session.rollback()
            return "409"

    async def _user_batch(idx: int) -> str:
        session = _FakeTransactionalSession(store)
        try:
            _ref, _orders, created = await create_guest_order_batch(
                session,  # type: ignore[arg-type]
                GuestOrderBatchCreateRequest(
                    items=[GuestOrderBatchItem(product_id=pid, quantity=1)],
                    customer_name=f"Cart User {idx}",
                    customer_phone=f"987654320{idx}",
                    customer_email=f"cart{idx}@example.com",
                    delivery_address="45 Bus Stand Road, Tiruvannamalai",
                    idempotency_key=f"batch-user-{idx}-key",
                    confirmed=True,
                ),
            )
            return "OK" if created else "REPLAY"
        except ConflictError:
            await session.rollback()
            return "409"

    results = await asyncio.gather(
        _user_single(1),
        _user_single(2),
        _user_single(3),
        _user_batch(4),
        _user_batch(5),
    )

    assert results.count("OK") == 2, f"Expected exactly 2 succeeded orders, got {results}"
    assert results.count("409") == 3, f"Expected exactly 3 conflicts, got {results}"
    assert product.reserved_quantity == 2
    assert len(store.orders) == 2


async def test_concurrent_reverse_order_carts_lock_in_sorted_uuid_order() -> None:
    """User A orders [B, A] and User B orders [A, B] -> both lock in identical ascending UUID order."""
    pid_a, pid_b = sorted([uuid4(), uuid4()], key=str)
    store = _LockedRowStore(
        {
            pid_a: SimpleNamespace(
                id=pid_a,
                name="Charger 65W",
                sku="CHG-65",
                price_paise=89900,
                stock_quantity=10,
                reserved_quantity=0,
                track_inventory=True,
                is_published=True,
                is_archived=False,
            ),
            pid_b: SimpleNamespace(
                id=pid_b,
                name="Neckband Pro",
                sku="NB-PRO",
                price_paise=129900,
                stock_quantity=10,
                reserved_quantity=0,
                track_inventory=True,
                is_published=True,
                is_archived=False,
            ),
        }
    )

    async def _place(items: list[GuestOrderBatchItem], key: str, phone: str) -> None:
        session = _FakeTransactionalSession(store)
        await create_guest_order_batch(
            session,  # type: ignore[arg-type]
            GuestOrderBatchCreateRequest(
                items=items,
                customer_name="Shopper",
                customer_phone=phone,
                customer_email="shopper@example.com",
                delivery_address="10 Anna Salai, Tiruvannamalai",
                idempotency_key=key,
                confirmed=True,
            ),
        )

    await asyncio.gather(
        _place(
            [GuestOrderBatchItem(product_id=pid_b, quantity=1), GuestOrderBatchItem(product_id=pid_a, quantity=1)],
            "reverse-order-key-1",
            "9000000001",
        ),
        _place(
            [GuestOrderBatchItem(product_id=pid_a, quantity=1), GuestOrderBatchItem(product_id=pid_b, quantity=1)],
            "reverse-order-key-2",
            "9000000002",
        ),
    )

    assert len(store.lock_acquisition_trace) == 2
    assert store.lock_acquisition_trace[0] == [pid_a, pid_b]
    assert store.lock_acquisition_trace[1] == [pid_a, pid_b]
    assert store.products[pid_a].reserved_quantity == 2
    assert store.products[pid_b].reserved_quantity == 2


async def test_single_item_batch_retry_never_leaks_other_customers_orders() -> None:
    """Regression test: retrying a 1-item batch MUST return only that caller's order."""
    pid = uuid4()
    product = SimpleNamespace(
        id=pid,
        name="Tempered Glass",
        sku="TG-100",
        price_paise=19900,
        stock_quantity=10,
        reserved_quantity=0,
        track_inventory=True,
        is_published=True,
        is_archived=False,
    )
    store = _LockedRowStore({pid: product})

    # Customer A places a 1-item batch (order_no has NO -1 suffix).
    ref_a, orders_a, created_a = await create_guest_order_batch(
        _FakeTransactionalSession(store),  # type: ignore[arg-type]
        GuestOrderBatchCreateRequest(
            items=[GuestOrderBatchItem(product_id=pid, quantity=1)],
            customer_name="Alice",
            customer_phone="9111111111",
            customer_email="alice@example.com",
            delivery_address="Alice House, Mangalam 606752",
            idempotency_key="alice-idem-key-1",
            confirmed=True,
        ),
    )
    assert created_a is True
    assert len(orders_a) == 1
    assert orders_a[0].order_no == ref_a

    # Customer B places an unrelated order.
    ref_b, orders_b, created_b = await create_guest_order_batch(
        _FakeTransactionalSession(store),  # type: ignore[arg-type]
        GuestOrderBatchCreateRequest(
            items=[GuestOrderBatchItem(product_id=pid, quantity=2)],
            customer_name="Bob",
            customer_phone="9222222222",
            customer_email="bob@example.com",
            delivery_address="Bob House, Tiruvannamalai",
            idempotency_key="bob-idem-key-2",
            confirmed=True,
        ),
    )
    assert created_b is True
    assert ref_b != ref_a

    # Customer A retries the exact same idempotency_key.
    retry_ref, retry_orders, retry_created = await create_guest_order_batch(
        _FakeTransactionalSession(store),  # type: ignore[arg-type]
        GuestOrderBatchCreateRequest(
            items=[GuestOrderBatchItem(product_id=pid, quantity=1)],
            customer_name="Alice",
            customer_phone="9111111111",
            customer_email="alice@example.com",
            delivery_address="Alice House, Mangalam 606752",
            idempotency_key="alice-idem-key-1",
            confirmed=True,
        ),
    )
    assert retry_created is False
    assert retry_ref == ref_a
    assert len(retry_orders) == 1
    assert retry_orders[0].order_no == orders_a[0].order_no
    assert retry_orders[0].customer_phone == "9111111111"
    # Stock must NOT be double-reserved on retry.
    assert product.reserved_quantity == 3
    assert len(orders_b) == 1


async def test_batch_integrity_error_returns_existing_order_instead_of_409() -> None:
    """Simultaneous double-click hitting IntegrityError returns the winning batch safely."""
    pid = uuid4()
    product = SimpleNamespace(
        id=pid,
        name="Fast Cable",
        sku="FC-1",
        price_paise=29900,
        stock_quantity=5,
        reserved_quantity=0,
        track_inventory=True,
        is_published=True,
        is_archived=False,
    )
    winning_order = GuestOrder(
        id=uuid4(),
        order_no="HT-ORD-AABBCCDD-1",
        product_id=pid,
        product_name="Fast Cable",
        product_sku="FC-1",
        unit_price_paise=29900,
        quantity=1,
        total_paise=29900,
        customer_name="Alice",
        customer_phone="9111111111",
        customer_email="alice@example.com",
        delivery_address="12 Main Road, Mangalam",
        status="PENDING",
        payment_method="GPAY",
        payment_status="PENDING_VERIFICATION",
        idempotency_key="dup-click-key-1:1",
        confirmed_at=datetime.now(UTC),
    )
    winning_order.created_at = datetime.now(UTC)
    winning_order.updated_at = datetime.now(UTC)

    db = AsyncMock()
    db.add = MagicMock()
    empty_res = MagicMock()
    empty_res.scalars.return_value.all.return_value = []
    prod_res = MagicMock()
    prod_res.scalars.return_value.all.return_value = [product]
    retry_res = MagicMock()
    retry_res.scalars.return_value.all.return_value = [winning_order]
    db.execute.side_effect = [empty_res, prod_res, retry_res]
    db.commit.side_effect = IntegrityError("dup", {}, Exception("unique violation"))

    ref, orders, created = await create_guest_order_batch(
        db,
        GuestOrderBatchCreateRequest(
            items=[GuestOrderBatchItem(product_id=pid, quantity=1)],
            customer_name="Alice",
            customer_phone="9111111111",
            customer_email="alice@example.com",
            delivery_address="12 Main Road, Mangalam",
            idempotency_key="dup-click-key-1",
            confirmed=True,
        ),
    )
    assert created is False
    assert ref == "HT-ORD-AABBCCDD"
    assert len(orders) == 1
    assert orders[0].order_no == "HT-ORD-AABBCCDD-1"
    db.rollback.assert_awaited_once()


async def test_two_staff_cancelling_same_order_releases_stock_once() -> None:
    """Concurrent double-cancellation must release reserved_quantity exactly once."""
    pid = uuid4()
    oid = uuid4()
    product = SimpleNamespace(
        id=pid,
        name="Adapter",
        sku="ADP-1",
        track_inventory=True,
        stock_quantity=5,
        reserved_quantity=3,
    )
    order = GuestOrder(
        id=oid,
        order_no="HT-ORD-CANCEL01",
        product_id=pid,
        product_name="Adapter",
        product_sku="ADP-1",
        unit_price_paise=49900,
        quantity=3,
        total_paise=149700,
        customer_name="Customer",
        customer_phone="9000000099",
        delivery_address="12 Road, TVM",
        status="PENDING",
        payment_method="GPAY",
        payment_status="PENDING_VERIFICATION",
        confirmed_at=datetime.now(UTC),
    )
    store = _LockedRowStore({pid: product})
    store.orders[oid] = order
    store.order_locks[oid] = asyncio.Lock()

    async def _cancel() -> str:
        res = await update_guest_order_status(
            _FakeTransactionalSession(store),  # type: ignore[arg-type]
            order_id=oid,
            new_status="CANCELLED",
            actor_id=uuid4(),
        )
        return res.status

    statuses = await asyncio.gather(_cancel(), _cancel())
    assert statuses == ["CANCELLED", "CANCELLED"]
    assert product.reserved_quantity == 0


async def test_idempotency_key_rejects_like_wildcards_and_colons() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _override_db
    pid = str(uuid4())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
        for bad_key in ("wildcard%key", "under_score", "colon:spoof", "space in key"):
            r1 = await client.post(
                "/api/v1/orders/guest",
                json={
                    "product_id": pid,
                    "quantity": 1,
                    "customer_name": "Test User",
                    "customer_phone": "9876543210",
                    "delivery_address": "12 Main Road, Tiruvannamalai",
                    "idempotency_key": bad_key,
                    "confirmed": True,
                },
            )
            r2 = await client.post(
                "/api/v1/orders/guest/batch",
                json={
                    "items": [{"product_id": pid, "quantity": 1}],
                    "customer_name": "Test User",
                    "customer_phone": "9876543210",
                    "delivery_address": "12 Main Road, Tiruvannamalai",
                    "idempotency_key": bad_key,
                    "confirmed": True,
                },
            )
            assert r1.status_code == 422, f"single order accepted bad key {bad_key!r}"
            assert r2.status_code == 422, f"batch order accepted bad key {bad_key!r}"


async def test_idempotent_retry_skips_duplicate_email_and_tracks_batch_group_ref() -> None:
    """HTTP route test: idempotent replay skips email; /track resolves multi-item batch group ref."""
    app = create_app(
        Settings(
            app_env="development",
            supabase_url="https://example.supabase.co",
            email_webhook_url="https://script.google.com/macros/s/AKfycbTestWebhook12345/exec",
            email_webhook_secret="test-secret-123456",
        )
    )
    now = datetime.now(UTC)
    existing_batch = [
        GuestOrder(
            id=uuid4(),
            order_no="HT-ORD-1234ABCD-1",
            product_id=uuid4(),
            product_name="USB-C Cable",
            product_sku="USB-1",
            unit_price_paise=29900,
            quantity=1,
            total_paise=29900,
            customer_name="Priya",
            customer_phone="9876501234",
            customer_email="priya@example.com",
            delivery_address="12 Main Road, Mangalam",
            status="PENDING",
            payment_method="GPAY",
            payment_status="PENDING_VERIFICATION",
            idempotency_key="retry-key-http-1:1",
            confirmed_at=now,
        ),
        GuestOrder(
            id=uuid4(),
            order_no="HT-ORD-1234ABCD-2",
            product_id=uuid4(),
            product_name="Fast Charger",
            product_sku="CHG-1",
            unit_price_paise=79900,
            quantity=2,
            total_paise=159800,
            customer_name="Priya",
            customer_phone="9876501234",
            customer_email="priya@example.com",
            delivery_address="12 Main Road, Mangalam",
            status="PENDING",
            payment_method="GPAY",
            payment_status="PENDING_VERIFICATION",
            idempotency_key="retry-key-http-1:2",
            confirmed_at=now,
        ),
    ]
    for o in existing_batch:
        o.created_at = now
        o.updated_at = now

    async def _override_db() -> AsyncIterator[AsyncMock]:
        db = AsyncMock()
        r_exact = MagicMock()
        r_exact.scalar_one_or_none.return_value = None
        r_batch = MagicMock()
        r_batch.scalars.return_value.all.return_value = existing_batch
        db.execute.side_effect = [r_exact, r_batch]
        yield db

    app.dependency_overrides[get_db_session] = _override_db

    with patch("app.modules.services.router.notify_order_batch_submitted") as mock_email:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            with patch(
                "app.modules.services.router.create_guest_order_batch",
                new=AsyncMock(return_value=("HT-ORD-1234ABCD", existing_batch, False)),
            ):
                resp = await client.post(
                    "/api/v1/orders/guest/batch",
                    json={
                        "items": [{"product_id": str(existing_batch[0].product_id), "quantity": 1}],
                        "customer_name": "Priya",
                        "customer_phone": "9876501234",
                        "customer_email": "priya@example.com",
                        "delivery_address": "12 Main Road, Mangalam",
                        "idempotency_key": "retry-key-http-1",
                        "confirmed": True,
                    },
                )
            assert resp.status_code == 201
            assert resp.json()["group_reference_no"] == "HT-ORD-1234ABCD"
            mock_email.assert_not_called()

            # Track by shared group reference HT-ORD-1234ABCD
            track_resp = await client.post(
                "/api/v1/track",
                json={"reference_no": "HT-ORD-1234ABCD", "phone": "+91 98765 01234"},
            )
            assert track_resp.status_code == 200
            body = track_resp.json()
            assert body["reference_no"] == "HT-ORD-1234ABCD"
            assert body["quantity"] == 3
            assert body["total_paise"] == 189700
            assert body["unit_price_paise"] == 0
            assert "2 items:" in body["product_name"]


async def test_ten_simultaneous_users_cart_add_and_purchase_stress() -> None:
    """10 distinct users build carts (duplicates, reverse orders, single+batch) and buy at the exact same instant."""
    prod_ids = sorted([uuid4(), uuid4(), uuid4(), uuid4()], key=str)
    pid_a, pid_b, pid_c, pid_d = prod_ids
    store = _LockedRowStore(
        {
            pid_a: SimpleNamespace(
                id=pid_a,
                name="SUPERVOOC Cable",
                sku="CAB-A",
                price_paise=39900,
                stock_quantity=3,  # Hot low-stock item
                reserved_quantity=0,
                track_inventory=True,
                is_published=True,
                is_archived=False,
            ),
            pid_b: SimpleNamespace(
                id=pid_b,
                name="65W Fast Charger",
                sku="CHG-B",
                price_paise=89900,
                stock_quantity=5,
                reserved_quantity=0,
                track_inventory=True,
                is_published=True,
                is_archived=False,
            ),
            pid_c: SimpleNamespace(
                id=pid_c,
                name="boAt Neckband",
                sku="NB-C",
                price_paise=129900,
                stock_quantity=8,
                reserved_quantity=0,
                track_inventory=True,
                is_published=True,
                is_archived=False,
            ),
            pid_d: SimpleNamespace(
                id=pid_d,
                name="Tempered Glass",
                sku="TG-D",
                price_paise=19900,
                stock_quantity=12,
                reserved_quantity=0,
                track_inventory=True,
                is_published=True,
                is_archived=False,
            ),
        }
    )

    # All 11 checkout requests (10 distinct users + 1 simultaneous double-click by User 5)
    # wait at a barrier so they hit checkout at the exact same instant.
    barrier = asyncio.Barrier(11)

    async def _run_cart_user(
        label: str,
        phone: str,
        cart_lines: list[tuple[UUID, int]],
        idem_key: str,
        build_delay: float = 0.0,
    ) -> tuple[str, str, str, list[GuestOrder]]:
        # Simulate user adding products into their cart one by one
        cart: list[GuestOrderBatchItem] = []
        for pid, qty in cart_lines:
            await asyncio.sleep(build_delay)
            cart.append(GuestOrderBatchItem(product_id=pid, quantity=qty))
        await barrier.wait()
        session = _FakeTransactionalSession(store)
        try:
            ref, orders, created = await create_guest_order_batch(
                session,  # type: ignore[arg-type]
                GuestOrderBatchCreateRequest(
                    items=cart,
                    customer_name=label,
                    customer_phone=phone,
                    customer_email=f"{label.lower()}@example.com",
                    delivery_address="12 Main Road, Mangalam 606752",
                    idempotency_key=idem_key,
                    confirmed=True,
                ),
            )
            return (label, "OK" if created else "REPLAY", ref, orders)
        except ConflictError:
            await session.rollback()
            return (label, "409", "", [])

    async def _run_single_user(
        label: str,
        phone: str,
        pid: UUID,
        qty: int,
        idem_key: str,
    ) -> tuple[str, str, str, list[GuestOrder]]:
        await barrier.wait()
        session = _FakeTransactionalSession(store)
        try:
            order, created = await create_guest_order(
                session,  # type: ignore[arg-type]
                GuestOrderCreateRequest(
                    product_id=pid,
                    quantity=qty,
                    customer_name=label,
                    customer_phone=phone,
                    customer_email=f"{label.lower()}@example.com",
                    delivery_address="45 Bus Stand Road, Tiruvannamalai",
                    idempotency_key=idem_key,
                    confirmed=True,
                ),
            )
            return (label, "OK" if created else "REPLAY", order.order_no, [order])
        except ConflictError:
            await session.rollback()
            return (label, "409", "", [])

    outcomes = await asyncio.gather(
        # User 1: Cart [A, B]
        _run_cart_user("User1", "9000000001", [(pid_a, 1), (pid_b, 1)], "u1-cart-key-0001", 0.002),
        # User 2: Cart [B, A] (reverse order)
        _run_cart_user("User2", "9000000002", [(pid_b, 1), (pid_a, 1)], "u2-cart-key-0002", 0.003),
        # User 3: Cart [A, C, A] (duplicate line merge -> A=2, C=1)
        _run_cart_user("User3", "9000000003", [(pid_a, 1), (pid_c, 1), (pid_a, 1)], "u3-cart-key-0003", 0.002),
        # User 4: Single Order Now [A=1]
        _run_single_user("User4", "9000000004", pid_a, 1, "u4-single-key-004"),
        # User 5: Cart [D=2, C=1, B=1]
        _run_cart_user("User5", "9000000005", [(pid_d, 2), (pid_c, 1), (pid_b, 1)], "u5-cart-key-0005", 0.001),
        # User 5 DOUBLE-CLICK retry with exact same idempotency_key at the exact same instant
        _run_cart_user("User5-Retry", "9000000005", [(pid_d, 2), (pid_c, 1), (pid_b, 1)], "u5-cart-key-0005", 0.001),
        # User 6: Cart [C=2, D=3]
        _run_cart_user("User6", "9000000006", [(pid_c, 2), (pid_d, 3)], "u6-cart-key-0006", 0.002),
        # User 7: Cart [B=2, D=2]
        _run_cart_user("User7", "9000000007", [(pid_b, 2), (pid_d, 2)], "u7-cart-key-0007", 0.002),
        # User 8: Single Order Now [B=2]
        _run_single_user("User8", "9000000008", pid_b, 2, "u8-single-key-008"),
        # User 9: Cart [A=1, D=1]
        _run_cart_user("User9", "9000000009", [(pid_a, 1), (pid_d, 1)], "u9-cart-key-0009", 0.001),
        # User 10: Cart [C=2, B=1, D=1]
        _run_cart_user("User10", "9000000010", [(pid_c, 2), (pid_b, 1), (pid_d, 1)], "u10-cart-key-010", 0.001),
    )

    phone_by_label = {
        "User1": "9000000001",
        "User2": "9000000002",
        "User3": "9000000003",
        "User4": "9000000004",
        "User5": "9000000005",
        "User5-Retry": "9000000005",
        "User6": "9000000006",
        "User7": "9000000007",
        "User8": "9000000008",
        "User9": "9000000009",
        "User10": "9000000010",
    }

    # 1. Zero overselling on EVERY product
    for pid, prod in store.products.items():
        assert prod.reserved_quantity <= prod.stock_quantity, f"Oversold {prod.sku}!"
        # 2. Exact inventory accounting matches committed orders
        committed_qty = sum(o.quantity for o in store.orders.values() if o.product_id == pid)
        assert prod.reserved_quantity == committed_qty, (
            f"Drift on {prod.sku}: reserved={prod.reserved_quantity} != committed={committed_qty}"
        )

    # 3. Every rejected cart rolled back cleanly (ZERO partial/orphan reservations!)
    for label, status, _ref, orders in outcomes:
        if status == "409":
            # User5 and User5-Retry share phone; only check solo users for zero orders
            if not label.startswith("User5"):
                orphans = [o for o in store.orders.values() if o.customer_phone == phone_by_label[label]]
                assert orphans == [], f"Partial orphan order left for rejected {label}: {orphans}"
        else:
            # 4. Zero cross-customer order leakage
            assert orders, f"{label} returned {status} with empty orders list"
            for ord_row in orders:
                assert ord_row.customer_phone == phone_by_label[label]

    # 5. Deadlock prevention: every lock acquisition trace is strictly sorted ascending by UUID string
    for trace in store.lock_acquisition_trace:
        assert trace == sorted(trace, key=str), f"Out-of-order lock acquisition detected: {trace}"

    # 6. Double-click safety for User5 + User5-Retry
    u5_pair = [o for o in outcomes if o[0].startswith("User5")]
    u5_committed = [o for o in store.orders.values() if o.customer_phone == "9000000005"]
    if any(s in {"OK", "REPLAY"} for _, s, _, _ in u5_pair):
        # Must store exactly 3 lines (D, C, B), NEVER 6 lines!
        assert len(u5_committed) == 3, f"Double-click duplicated User5 order lines: {len(u5_committed)}"
        refs = {r for _, s, r, _ in u5_pair if s in {"OK", "REPLAY"}}
        assert len(refs) == 1, f"Double-click returned different refs: {refs}"
    else:
        assert u5_committed == []

    # 7. At least some orders succeeded AND at least one contested request returned 409
    assert any(s == "OK" for _, s, _, _ in outcomes)
    assert any(s == "409" for _, s, _, _ in outcomes)


async def test_double_click_on_last_single_unit_returns_confirmed_order_not_409() -> None:
    """When only 1 unit remains and a buyer double-clicks simultaneously, both clicks get the confirmed order."""
    pid = uuid4()
    product = SimpleNamespace(
        id=pid,
        name="Last One Charger",
        sku="LAST-1",
        price_paise=99900,
        stock_quantity=1,
        reserved_quantity=0,
        track_inventory=True,
        is_published=True,
        is_archived=False,
    )
    store = _LockedRowStore({pid: product})
    barrier = asyncio.Barrier(2)

    async def _click() -> tuple[str, str]:
        await barrier.wait()
        ref, orders, created = await create_guest_order_batch(
            _FakeTransactionalSession(store),  # type: ignore[arg-type]
            GuestOrderBatchCreateRequest(
                items=[GuestOrderBatchItem(product_id=pid, quantity=1)],
                customer_name="Fast Clicker",
                customer_phone="9888877777",
                customer_email="click@example.com",
                delivery_address="12 Main Road, Mangalam 606752",
                idempotency_key="last-unit-dblclick-1",
                confirmed=True,
            ),
        )
        assert len(orders) == 1
        return (ref, "OK" if created else "REPLAY")

    r1, r2 = await asyncio.gather(_click(), _click())
    assert r1[0] == r2[0]
    assert sorted([r1[1], r2[1]]) == ["OK", "REPLAY"]
    assert product.reserved_quantity == 1
    assert len(store.orders) == 1
