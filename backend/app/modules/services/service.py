"""Business logic, strict state machines, phone verification, and transactional outbox."""

import hmac
import re
import secrets
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError, ConflictError, ErrorCode, NotFoundError
from app.modules.auth.service import record_audit_log
from app.modules.catalog.models import InventoryMovement, Product
from app.modules.services.models import (
    CctvRequest,
    GuestOrder,
    OutboxEvent,
    Quotation,
    RepairRequest,
    RepairStatusHistory,
)
from app.modules.services.schemas import (
    CctvCreateRequest,
    GuestOrderBatchCreateRequest,
    GuestOrderCreateRequest,
    QuotationLineItem,
    RepairCreateRequest,
)

# Strict server-validated state machines (Section 11).
REPAIR_TRANSITIONS: dict[str, frozenset[str]] = {
    "SUBMITTED": frozenset({"REVIEWING", "ACCEPTED", "CANCELLED"}),
    "REVIEWING": frozenset({"ACCEPTED", "SCHEDULED", "CANCELLED"}),
    "ACCEPTED": frozenset({"SCHEDULED", "IN_PROGRESS", "CANCELLED"}),
    "SCHEDULED": frozenset({"IN_PROGRESS", "CANCELLED"}),
    "IN_PROGRESS": frozenset({"WAITING_FOR_PARTS", "READY_FOR_PICKUP", "CANCELLED"}),
    "WAITING_FOR_PARTS": frozenset({"IN_PROGRESS", "READY_FOR_PICKUP", "CANCELLED"}),
    "READY_FOR_PICKUP": frozenset({"COMPLETED", "CANCELLED"}),
    "COMPLETED": frozenset(),
    "CANCELLED": frozenset(),
}

CCTV_TRANSITIONS: dict[str, frozenset[str]] = {
    "INQUIRY": frozenset({"REVIEWING", "SITE_VISIT", "CANCELLED"}),
    "REVIEWING": frozenset({"SITE_VISIT", "QUOTED", "CANCELLED"}),
    "SITE_VISIT": frozenset({"QUOTED", "CANCELLED"}),
    "QUOTED": frozenset({"ACCEPTED", "DECLINED", "CANCELLED"}),
    "ACCEPTED": frozenset({"SCHEDULED", "COMPLETED", "CANCELLED"}),
    "DECLINED": frozenset(),
    "SCHEDULED": frozenset({"COMPLETED", "CANCELLED"}),
    "COMPLETED": frozenset(),
    "CANCELLED": frozenset(),
}

ORDER_TRANSITIONS: dict[str, frozenset[str]] = {
    "PENDING": frozenset({"CONFIRMED", "CANCELLED"}),
    "CONFIRMED": frozenset({"PROCESSING", "CANCELLED"}),
    "PROCESSING": frozenset({"SHIPPED", "COMPLETED", "CANCELLED"}),
    "SHIPPED": frozenset({"COMPLETED"}),
    "COMPLETED": frozenset(),
    "CANCELLED": frozenset(),
}

_DIGITS_ONLY = re.compile(r"\D+")


def normalize_phone(raw: str) -> str:
    digits = _DIGITS_ONLY.sub("", raw)
    if len(digits) < 10 or len(digits) > 15:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Enter a valid phone number (10–15 digits).", status_code=422)
    return digits[-10:] if len(digits) >= 10 else digits


def phones_match(stored_normalized: str, supplied_raw: str) -> bool:
    supplied = normalize_phone(supplied_raw)
    return hmac.compare_digest(stored_normalized, supplied)


def generate_reference(prefix: str) -> str:
    token = secrets.token_hex(4).upper()
    return f"HT-{prefix}-{token}"


def validate_transition(table: dict[str, frozenset[str]], current: str, target: str) -> None:
    if target == current:
        return
    allowed = table.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(f"Cannot change status from {current} to {target}.")


def enqueue_outbox(
    session: AsyncSession,
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict[str, object],
) -> None:
    session.add(
        OutboxEvent(
            event_type=event_type,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            payload_json=payload,
            status="PENDING",
        )
    )


# --- Repairs ---


async def create_repair_request(session: AsyncSession, payload: RepairCreateRequest) -> RepairRequest:
    now = datetime.now(UTC)
    repair = RepairRequest(
        ticket_no=generate_reference("REP"),
        device_type=payload.device_type,
        brand=payload.brand.strip(),
        model=payload.model.strip(),
        issue_description=payload.issue_description.strip(),
        customer_name=payload.customer_name.strip(),
        customer_phone=normalize_phone(payload.customer_phone),
        customer_email=str(payload.customer_email).lower() if payload.customer_email else None,
        status="SUBMITTED",
        confirmed_at=now,
    )
    session.add(repair)
    await session.flush()

    session.add(
        RepairStatusHistory(
            repair_id=repair.id,
            from_status=None,
            to_status="SUBMITTED",
            note="Repair inspection request submitted and confirmed by customer.",
            is_public=True,
        )
    )
    enqueue_outbox(
        session,
        event_type="repair.submitted",
        aggregate_type="repair_request",
        aggregate_id=str(repair.id),
        payload={"ticket_no": repair.ticket_no, "device_type": repair.device_type},
    )
    await session.commit()
    return await get_repair_by_id(session, repair.id)


async def get_repair_by_id(session: AsyncSession, repair_id: UUID) -> RepairRequest:
    stmt = select(RepairRequest).options(selectinload(RepairRequest.history)).where(RepairRequest.id == repair_id)
    repair = (await session.execute(stmt)).scalar_one_or_none()
    if repair is None:
        raise NotFoundError("Repair request not found.")
    return repair


async def list_repairs(session: AsyncSession, *, limit: int = 50, offset: int = 0) -> list[RepairRequest]:
    stmt = (
        select(RepairRequest)
        .options(selectinload(RepairRequest.history))
        .order_by(RepairRequest.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.execute(stmt)).scalars().all())


async def update_repair_status(
    session: AsyncSession,
    *,
    repair_id: UUID,
    new_status: str,
    note: str | None,
    is_public: bool,
    actor_id: UUID,
    request_id: str | None = None,
) -> RepairRequest:
    repair = (
        await session.execute(select(RepairRequest).where(RepairRequest.id == repair_id).with_for_update())
    ).scalar_one_or_none()
    if repair is None:
        raise NotFoundError("Repair request not found.")
    validate_transition(REPAIR_TRANSITIONS, repair.status, new_status)
    old_status = repair.status
    repair.status = new_status

    session.add(
        RepairStatusHistory(
            repair_id=repair.id,
            from_status=old_status,
            to_status=new_status,
            note=note.strip() if note else None,
            is_public=is_public,
            actor_id=actor_id,
        )
    )
    record_audit_log(
        session,
        actor_id=actor_id,
        action="repair.status_updated",
        entity_type="repair_request",
        entity_id=str(repair.id),
        summary=f"{repair.ticket_no}: {old_status} -> {new_status}",
        metadata={"from": old_status, "to": new_status},
        request_id=request_id,
    )
    enqueue_outbox(
        session,
        event_type="repair.status_updated",
        aggregate_type="repair_request",
        aggregate_id=str(repair.id),
        payload={"ticket_no": repair.ticket_no, "status": new_status},
    )
    await session.commit()
    return await get_repair_by_id(session, repair.id)


# --- CCTV & Quotations ---


async def create_cctv_request(session: AsyncSession, payload: CctvCreateRequest) -> CctvRequest:
    cctv = CctvRequest(
        reference_no=generate_reference("CCTV"),
        property_type=payload.property_type,
        camera_count=payload.camera_count,
        site_city_area=payload.site_city_area.strip(),
        site_address=payload.site_address.strip(),
        notes=payload.notes.strip() if payload.notes else None,
        customer_name=payload.customer_name.strip(),
        customer_phone=normalize_phone(payload.customer_phone),
        customer_email=str(payload.customer_email).lower() if payload.customer_email else None,
        status="INQUIRY",
        confirmed_at=datetime.now(UTC),
    )
    session.add(cctv)
    await session.flush()
    enqueue_outbox(
        session,
        event_type="cctv.submitted",
        aggregate_type="cctv_request",
        aggregate_id=str(cctv.id),
        payload={"reference_no": cctv.reference_no, "camera_count": cctv.camera_count},
    )
    await session.commit()
    return await get_cctv_by_id(session, cctv.id)


async def get_cctv_by_id(session: AsyncSession, cctv_id: UUID) -> CctvRequest:
    stmt = select(CctvRequest).options(selectinload(CctvRequest.quotations)).where(CctvRequest.id == cctv_id)
    cctv = (await session.execute(stmt)).scalar_one_or_none()
    if cctv is None:
        raise NotFoundError("CCTV request not found.")
    return cctv


async def list_cctv_requests(session: AsyncSession, *, limit: int = 50, offset: int = 0) -> list[CctvRequest]:
    stmt = (
        select(CctvRequest)
        .options(selectinload(CctvRequest.quotations))
        .order_by(CctvRequest.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await session.execute(stmt)).scalars().all())


async def update_cctv_status(
    session: AsyncSession,
    *,
    cctv_id: UUID,
    new_status: str,
    actor_id: UUID,
    request_id: str | None = None,
) -> CctvRequest:
    cctv = (
        await session.execute(select(CctvRequest).where(CctvRequest.id == cctv_id).with_for_update())
    ).scalar_one_or_none()
    if cctv is None:
        raise NotFoundError("CCTV request not found.")
    validate_transition(CCTV_TRANSITIONS, cctv.status, new_status)
    old = cctv.status
    cctv.status = new_status
    record_audit_log(
        session,
        actor_id=actor_id,
        action="cctv.status_updated",
        entity_type="cctv_request",
        entity_id=str(cctv.id),
        summary=f"{cctv.reference_no}: {old} -> {new_status}",
        request_id=request_id,
    )
    await session.commit()
    return await get_cctv_by_id(session, cctv.id)


async def create_quotation(
    session: AsyncSession,
    *,
    cctv_id: UUID,
    items: list[QuotationLineItem],
    notes: str | None,
    actor_id: UUID,
    request_id: str | None = None,
) -> Quotation:
    cctv = (
        await session.execute(select(CctvRequest).where(CctvRequest.id == cctv_id).with_for_update())
    ).scalar_one_or_none()
    if cctv is None:
        raise NotFoundError("CCTV request not found.")
    if cctv.status in {"COMPLETED", "CANCELLED", "DECLINED"}:
        raise ConflictError(f"Cannot issue a quotation when request status is {cctv.status}.")

    total_paise = sum(item.quantity * item.unit_price_paise for item in items)
    quote = Quotation(
        quote_no=generate_reference("QT"),
        cctv_request_id=cctv.id,
        items_json=[item.model_dump() for item in items],
        total_paise=total_paise,
        notes=notes.strip() if notes else None,
        status="SENT",
        created_by=actor_id,
    )
    session.add(quote)
    cctv.status = "QUOTED"
    await session.flush()

    record_audit_log(
        session,
        actor_id=actor_id,
        action="quotation.created",
        entity_type="quotation",
        entity_id=str(quote.id),
        summary=f"Issued quotation {quote.quote_no} for {cctv.reference_no} ({total_paise} paise)",
        metadata={"quote_no": quote.quote_no, "total_paise": total_paise},
        request_id=request_id,
    )
    enqueue_outbox(
        session,
        event_type="quotation.sent",
        aggregate_type="quotation",
        aggregate_id=str(quote.id),
        payload={"quote_no": quote.quote_no, "reference_no": cctv.reference_no},
    )
    await session.commit()
    await session.refresh(quote)
    return quote


async def accept_quotation_guest(
    session: AsyncSession,
    *,
    quotation_id: UUID,
    reference_no: str,
    phone: str,
) -> Quotation:
    # Lock quotation row to prevent concurrent double-acceptance race conditions.
    quote = (
        await session.execute(
            select(Quotation)
            .options(selectinload(Quotation.cctv_request))
            .where(Quotation.id == quotation_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if quote is None:
        raise NotFoundError("Quotation not found.")

    cctv = quote.cctv_request
    if cctv.reference_no != reference_no.strip().upper() or not phones_match(cctv.customer_phone, phone):
        raise NotFoundError("Quotation not found.")
    if quote.status != "SENT":
        raise ConflictError(f"Quotation cannot be accepted in status {quote.status}.")

    quote.status = "ACCEPTED"
    quote.accepted_at = datetime.now(UTC)
    cctv.status = "ACCEPTED"
    enqueue_outbox(
        session,
        event_type="quotation.accepted",
        aggregate_type="quotation",
        aggregate_id=str(quote.id),
        payload={"quote_no": quote.quote_no, "reference_no": cctv.reference_no},
    )
    await session.commit()
    await session.refresh(quote)
    return quote


# --- Confirmed Guest Product Orders ---


async def create_guest_order(session: AsyncSession, payload: GuestOrderCreateRequest) -> tuple[GuestOrder, bool]:
    if payload.idempotency_key:
        existing = (
            await session.execute(select(GuestOrder).where(GuestOrder.idempotency_key == payload.idempotency_key))
        ).scalar_one_or_none()
        if existing is not None:
            return existing, False

    # Lock product row to prevent overselling and ALWAYS compute totals server-side.
    stmt = (
        select(Product)
        .where(
            Product.id == payload.product_id,
            Product.is_published.is_(True),
            Product.is_archived.is_(False),
        )
        .with_for_update()
    )
    product = (await session.execute(stmt)).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Selected product is unavailable.")

    if product.track_inventory:
        available = product.stock_quantity - product.reserved_quantity
        if available < payload.quantity:
            await session.rollback()
            if payload.idempotency_key:
                existing_retry = (
                    await session.execute(
                        select(GuestOrder).where(GuestOrder.idempotency_key == payload.idempotency_key)
                    )
                ).scalar_one_or_none()
                if existing_retry is not None:
                    return existing_retry, False
            raise ConflictError("Insufficient stock available for the requested quantity.")
        product.reserved_quantity += payload.quantity
        session.add(
            InventoryMovement(
                product_id=product.id,
                delta_quantity=-payload.quantity,
                quantity_after=max(0, product.stock_quantity - product.reserved_quantity),
                reason="Reserved for confirmed guest order request",
                actor_id=None,
            )
        )

    unit_price = product.price_paise
    total_paise = unit_price * payload.quantity

    order = GuestOrder(
        order_no=generate_reference("ORD"),
        product_id=product.id,
        product_name=product.name,
        product_sku=product.sku,
        unit_price_paise=unit_price,
        quantity=payload.quantity,
        total_paise=total_paise,
        customer_name=payload.customer_name.strip(),
        customer_phone=normalize_phone(payload.customer_phone),
        customer_email=str(payload.customer_email).lower() if payload.customer_email else None,
        delivery_address=payload.delivery_address.strip(),
        notes=payload.notes.strip() if payload.notes else None,
        status="PENDING",
        payment_method="GPAY",
        payment_status="PENDING_VERIFICATION",
        idempotency_key=payload.idempotency_key,
        confirmed_at=datetime.now(UTC),
    )
    session.add(order)
    await session.flush()

    enqueue_outbox(
        session,
        event_type="order.submitted",
        aggregate_type="guest_order",
        aggregate_id=str(order.id),
        payload={"order_no": order.order_no, "total_paise": total_paise, "sku": product.sku},
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        if payload.idempotency_key:
            existing_retry = (
                await session.execute(select(GuestOrder).where(GuestOrder.idempotency_key == payload.idempotency_key))
            ).scalar_one_or_none()
            if existing_retry is not None:
                return existing_retry, False
        raise ConflictError("Order request conflicted with a concurrent submission. Please retry.") from None
    await session.refresh(order)
    return order, True


def _batch_group_ref(orders: list[GuestOrder]) -> str:
    first_no = orders[0].order_no
    if len(orders) > 1 or first_no.count("-") >= 3:
        return first_no.rsplit("-", 1)[0]
    return first_no


async def create_guest_order_batch(
    session: AsyncSession,
    payload: GuestOrderBatchCreateRequest,
) -> tuple[str, list[GuestOrder], bool]:
    """Atomically place a multi-product guest order with server-calculated totals.

    Locks all requested product rows in sorted UUID order to avoid deadlocks and
    stores one guest_orders row per product sharing the same batch prefix reference.
    """
    # Merge duplicate product IDs cleanly and enforce max 50 units per product.
    merged_qty: dict[UUID, int] = {}
    for item in payload.items:
        new_qty = merged_qty.get(item.product_id, 0) + item.quantity
        if new_qty > 50:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Maximum quantity per product is 50.",
                status_code=422,
            )
        merged_qty[item.product_id] = new_qty

    if payload.idempotency_key:
        # Match strictly by idempotency_key prefix (never order_no.like) to prevent
        # cross-customer order leakage on single-item batch retries.
        idem_prefix = f"{payload.idempotency_key}:%"
        all_existing = list(
            (
                await session.execute(
                    select(GuestOrder)
                    .where(GuestOrder.idempotency_key.like(idem_prefix))
                    .order_by(GuestOrder.order_no.asc())
                )
            )
            .scalars()
            .all()
        )
        if all_existing:
            return _batch_group_ref(all_existing), all_existing, False

    sorted_ids = sorted(merged_qty.keys(), key=str)
    products_stmt = (
        select(Product)
        .where(
            Product.id.in_(sorted_ids),
            Product.is_published.is_(True),
            Product.is_archived.is_(False),
        )
        .order_by(Product.id.asc())
        .with_for_update()
    )
    products = {p.id: p for p in (await session.execute(products_stmt)).scalars().all()}
    if len(products) != len(sorted_ids):
        raise NotFoundError("One or more selected products are unavailable.")

    batch_ref = generate_reference("ORD")
    normalized_phone = normalize_phone(payload.customer_phone)
    clean_name = payload.customer_name.strip()
    clean_email = str(payload.customer_email).lower() if payload.customer_email else None
    clean_address = payload.delivery_address.strip()
    raw_note = payload.notes.strip() if payload.notes and payload.notes.strip() else ""
    batch_note = f"[Batch {batch_ref}] {raw_note}".strip() if len(sorted_ids) > 1 else (raw_note or None)
    now = datetime.now(UTC)

    created_orders: list[GuestOrder] = []
    for idx, product_id in enumerate(sorted_ids, start=1):
        product = products[product_id]
        qty = merged_qty[product_id]
        if product.track_inventory:
            available = product.stock_quantity - product.reserved_quantity
            if available < qty:
                await session.rollback()
                if payload.idempotency_key:
                    idem_prefix = f"{payload.idempotency_key}:%"
                    existing_retry = list(
                        (
                            await session.execute(
                                select(GuestOrder)
                                .where(GuestOrder.idempotency_key.like(idem_prefix))
                                .order_by(GuestOrder.order_no.asc())
                            )
                        )
                        .scalars()
                        .all()
                    )
                    if existing_retry:
                        return _batch_group_ref(existing_retry), existing_retry, False
                raise ConflictError(f"Insufficient stock available for '{product.name}'.")
            product.reserved_quantity += qty
            session.add(
                InventoryMovement(
                    product_id=product.id,
                    delta_quantity=-qty,
                    quantity_after=max(0, product.stock_quantity - product.reserved_quantity),
                    reason=f"Reserved for confirmed multi-item order {batch_ref}",
                    actor_id=None,
                )
            )

        unit_price = product.price_paise
        line_total = unit_price * qty
        order_no = batch_ref if len(sorted_ids) == 1 else f"{batch_ref}-{idx}"
        idem_key = f"{payload.idempotency_key}:{idx}" if payload.idempotency_key else None

        order = GuestOrder(
            order_no=order_no,
            product_id=product.id,
            product_name=product.name,
            product_sku=product.sku,
            unit_price_paise=unit_price,
            quantity=qty,
            total_paise=line_total,
            customer_name=clean_name,
            customer_phone=normalized_phone,
            customer_email=clean_email,
            delivery_address=clean_address,
            notes=batch_note,
            status="PENDING",
            payment_method="GPAY",
            payment_status="PENDING_VERIFICATION",
            idempotency_key=idem_key,
            confirmed_at=now,
        )
        session.add(order)
        created_orders.append(order)

    await session.flush()
    combined_total = sum(o.total_paise for o in created_orders)
    enqueue_outbox(
        session,
        event_type="order.batch_submitted",
        aggregate_type="guest_order_batch",
        aggregate_id=batch_ref,
        payload={
            "group_reference_no": batch_ref,
            "item_count": len(created_orders),
            "total_paise": combined_total,
        },
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        if payload.idempotency_key:
            idem_prefix = f"{payload.idempotency_key}:%"
            existing_retry = list(
                (
                    await session.execute(
                        select(GuestOrder)
                        .where(GuestOrder.idempotency_key.like(idem_prefix))
                        .order_by(GuestOrder.order_no.asc())
                    )
                )
                .scalars()
                .all()
            )
            if existing_retry:
                return _batch_group_ref(existing_retry), existing_retry, False
        raise ConflictError("Order request conflicted with a concurrent submission. Please retry.") from None

    for order in created_orders:
        await session.refresh(order)
    return batch_ref, created_orders, True


async def list_guest_orders(session: AsyncSession, *, limit: int = 50, offset: int = 0) -> list[GuestOrder]:
    stmt = select(GuestOrder).order_by(GuestOrder.created_at.desc()).limit(limit).offset(offset)
    return list((await session.execute(stmt)).scalars().all())


async def update_guest_order_status(
    session: AsyncSession,
    *,
    order_id: UUID,
    new_status: str,
    actor_id: UUID,
    request_id: str | None = None,
) -> GuestOrder:
    order = (
        await session.execute(select(GuestOrder).where(GuestOrder.id == order_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Order not found.")
    validate_transition(ORDER_TRANSITIONS, order.status, new_status)
    old = order.status
    order.status = new_status

    # Release reserved stock atomically when cancelling a previously active order.
    if new_status == "CANCELLED" and old != "CANCELLED":
        product = (
            await session.execute(select(Product).where(Product.id == order.product_id).with_for_update())
        ).scalar_one_or_none()
        if product is not None and product.track_inventory:
            product.reserved_quantity = max(0, product.reserved_quantity - order.quantity)
            session.add(
                InventoryMovement(
                    product_id=product.id,
                    delta_quantity=order.quantity,
                    quantity_after=max(0, product.stock_quantity - product.reserved_quantity),
                    reason=f"Released reservation for cancelled order {order.order_no}",
                    actor_id=actor_id,
                )
            )

    record_audit_log(
        session,
        actor_id=actor_id,
        action="order.status_updated",
        entity_type="guest_order",
        entity_id=str(order.id),
        summary=f"{order.order_no}: {old} -> {new_status}",
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(order)
    return order


async def verify_guest_order_payment(
    session: AsyncSession,
    *,
    order_id: UUID,
    payment_status: str,
    gpay_utr: str | None,
    actor_id: UUID,
    request_id: str | None = None,
) -> GuestOrder:
    order = (
        await session.execute(select(GuestOrder).where(GuestOrder.id == order_id).with_for_update())
    ).scalar_one_or_none()
    if order is None:
        raise NotFoundError("Order not found.")
    if order.status == "CANCELLED" and payment_status == "VERIFIED":
        raise ConflictError("Cannot mark a cancelled order as payment verified.")

    cleaned_utr = gpay_utr.strip() if gpay_utr is not None else None
    if cleaned_utr:
        duplicate_utr = (
            await session.execute(
                select(GuestOrder.id).where(
                    GuestOrder.gpay_utr == cleaned_utr,
                    GuestOrder.id != order.id,
                )
            )
        ).scalar_one_or_none()
        if duplicate_utr is not None:
            raise ConflictError("This GPay UTR reference is already linked to another order.")

    old = order.payment_status
    order.payment_status = payment_status
    if gpay_utr is not None:
        order.gpay_utr = cleaned_utr or None
    if payment_status == "VERIFIED":
        order.payment_verified_at = datetime.now(UTC)
        order.payment_verified_by = actor_id
    else:
        order.payment_verified_at = None
        order.payment_verified_by = None

    record_audit_log(
        session,
        actor_id=actor_id,
        action="order.payment_updated",
        entity_type="guest_order",
        entity_id=str(order.id),
        summary=f"{order.order_no}: GPay payment {old} -> {payment_status}",
        metadata={"from": old, "to": payment_status, "has_utr": bool(order.gpay_utr)},
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(order)
    return order
