"""Public guest booking/order/tracking routes and STAFF/ADMIN operational endpoints."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.core.logging import request_id_ctx
from app.modules.auth.deps import get_db_session, require_staff_or_admin
from app.modules.auth.service import AuthorizedUser
from app.modules.notifications.service import (
    notify_cctv_submitted,
    notify_order_batch_submitted,
    notify_order_submitted,
    notify_order_updated,
    notify_quotation_accepted,
    notify_quotation_sent,
    notify_repair_status_updated,
    notify_repair_submitted,
    resolve_owner_email,
)
from app.modules.services.models import CctvRequest, GuestOrder, Quotation, RepairRequest
from app.modules.services.schemas import (
    CctvAdminResponse,
    CctvCreateRequest,
    CctvPublicSummary,
    CctvStatusUpdateRequest,
    GuestOrderAdminResponse,
    GuestOrderBatchCreateRequest,
    GuestOrderBatchResponse,
    GuestOrderCreateRequest,
    GuestOrderPublicSummary,
    OrderPaymentVerifyRequest,
    OrderStatusUpdateRequest,
    QuotationAcceptRequest,
    QuotationCreateRequest,
    QuotationLineItem,
    QuotationResponse,
    RepairAdminResponse,
    RepairCreateRequest,
    RepairHistoryItem,
    RepairPublicSummary,
    RepairStatusUpdateRequest,
    TrackLookupRequest,
)
from app.modules.services.service import (
    accept_quotation_guest,
    create_cctv_request,
    create_guest_order,
    create_guest_order_batch,
    create_quotation,
    create_repair_request,
    list_cctv_requests,
    list_guest_orders,
    list_repairs,
    phones_match,
    update_cctv_status,
    update_guest_order_status,
    update_repair_status,
    verify_guest_order_payment,
)
from app.modules.settings.router import get_or_default_settings

services_router = APIRouter(tags=["guest-services"])
staff_services_router = APIRouter(prefix="/staff", tags=["staff-operations"])

_ORDER_BATCH_REF_RE = re.compile(r"^HT-ORD-[A-F0-9]{8}$")


def _to_quote(q: Quotation) -> QuotationResponse:
    return QuotationResponse(
        id=q.id,
        quote_no=q.quote_no,
        items=[QuotationLineItem(**item) for item in q.items_json],
        total_paise=q.total_paise,
        notes=q.notes,
        status=q.status,
        accepted_at=q.accepted_at,
        created_at=q.created_at,
    )


def _to_repair_public(r: RepairRequest) -> RepairPublicSummary:
    return RepairPublicSummary(
        reference_no=r.ticket_no,
        device_type=r.device_type,
        brand=r.brand,
        model=r.model,
        status=r.status,
        created_at=r.created_at,
        updated_at=r.updated_at,
        history=[
            RepairHistoryItem(
                from_status=h.from_status,
                to_status=h.to_status,
                note=h.note,
                is_public=h.is_public,
                created_at=h.created_at,
            )
            for h in r.history
            if h.is_public
        ],
    )


def _to_repair_admin(r: RepairRequest) -> RepairAdminResponse:
    return RepairAdminResponse(
        id=r.id,
        ticket_no=r.ticket_no,
        device_type=r.device_type,
        brand=r.brand,
        model=r.model,
        issue_description=r.issue_description,
        customer_name=r.customer_name,
        customer_phone=r.customer_phone,
        customer_email=r.customer_email,
        status=r.status,
        confirmed_at=r.confirmed_at,
        created_at=r.created_at,
        updated_at=r.updated_at,
        history=[
            RepairHistoryItem(
                from_status=h.from_status,
                to_status=h.to_status,
                note=h.note,
                is_public=h.is_public,
                created_at=h.created_at,
            )
            for h in r.history
        ],
    )


def _to_cctv_public(c: CctvRequest) -> CctvPublicSummary:
    return CctvPublicSummary(
        reference_no=c.reference_no,
        property_type=c.property_type,
        camera_count=c.camera_count,
        site_city_area=c.site_city_area,
        status=c.status,
        created_at=c.created_at,
        updated_at=c.updated_at,
        quotations=[_to_quote(q) for q in c.quotations],
    )


def _to_cctv_admin(c: CctvRequest) -> CctvAdminResponse:
    return CctvAdminResponse(
        id=c.id,
        reference_no=c.reference_no,
        property_type=c.property_type,
        camera_count=c.camera_count,
        site_city_area=c.site_city_area,
        site_address=c.site_address,
        notes=c.notes,
        customer_name=c.customer_name,
        customer_phone=c.customer_phone,
        customer_email=c.customer_email,
        status=c.status,
        confirmed_at=c.confirmed_at,
        created_at=c.created_at,
        updated_at=c.updated_at,
        quotations=[_to_quote(q) for q in c.quotations],
    )


def _to_order_public(o: GuestOrder) -> GuestOrderPublicSummary:
    return GuestOrderPublicSummary(
        reference_no=o.order_no,
        product_name=o.product_name,
        product_sku=o.product_sku,
        quantity=o.quantity,
        unit_price_paise=o.unit_price_paise,
        total_paise=o.total_paise,
        status=o.status,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        created_at=o.created_at,
        updated_at=o.updated_at,
    )


def _to_order_admin(o: GuestOrder) -> GuestOrderAdminResponse:
    return GuestOrderAdminResponse(
        id=o.id,
        order_no=o.order_no,
        product_id=o.product_id,
        product_name=o.product_name,
        product_sku=o.product_sku,
        unit_price_paise=o.unit_price_paise,
        quantity=o.quantity,
        total_paise=o.total_paise,
        customer_name=o.customer_name,
        customer_phone=o.customer_phone,
        customer_email=o.customer_email,
        delivery_address=o.delivery_address,
        notes=o.notes,
        status=o.status,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        gpay_utr=o.gpay_utr,
        payment_verified_at=o.payment_verified_at,
        confirmed_at=o.confirmed_at,
        created_at=o.created_at,
        updated_at=o.updated_at,
    )


# --- Public guest submission routes (mandatory confirmed=True) ---


async def _owner_email(request: Request, session: AsyncSession) -> str | None:
    settings: Settings = request.app.state.settings
    if not settings.email_notifications_enabled:
        return None
    shop = await get_or_default_settings(session)
    return resolve_owner_email(settings, shop.email)


@services_router.post(
    "/repairs",
    response_model=RepairPublicSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed guest repair booking",
)
async def submit_repair(
    payload: RepairCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RepairPublicSummary:
    repair = await create_repair_request(session, payload)
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_repair_submitted,
            settings,
            owner_email=owner,
            ticket_no=repair.ticket_no,
            device_type=repair.device_type,
            brand=repair.brand,
            model=repair.model,
            issue_description=repair.issue_description,
            customer_name=repair.customer_name,
            customer_phone=repair.customer_phone,
            customer_email=repair.customer_email,
        )
    return _to_repair_public(repair)


@services_router.post(
    "/cctv-requests",
    response_model=CctvPublicSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed guest CCTV quotation inquiry",
)
async def submit_cctv_request(
    payload: CctvCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CctvPublicSummary:
    cctv = await create_cctv_request(session, payload)
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_cctv_submitted,
            settings,
            owner_email=owner,
            reference_no=cctv.reference_no,
            property_type=cctv.property_type,
            camera_count=cctv.camera_count,
            site_city_area=cctv.site_city_area,
            site_address=cctv.site_address,
            customer_name=cctv.customer_name,
            customer_phone=cctv.customer_phone,
            customer_email=cctv.customer_email,
            notes=cctv.notes,
        )
    return _to_cctv_public(cctv)


@services_router.post(
    "/orders/guest",
    response_model=GuestOrderPublicSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed guest product order request (server-calculated price)",
)
async def submit_guest_order(
    payload: GuestOrderCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> GuestOrderPublicSummary:
    order, created = await create_guest_order(session, payload)
    settings: Settings = request.app.state.settings
    if created and settings.email_notifications_enabled:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_order_submitted,
            settings,
            owner_email=owner,
            order_no=order.order_no,
            product_name=order.product_name,
            product_sku=order.product_sku,
            quantity=order.quantity,
            total_paise=order.total_paise,
            customer_name=order.customer_name,
            customer_phone=order.customer_phone,
            customer_email=order.customer_email,
            delivery_address=order.delivery_address,
            notes=order.notes,
        )
    return _to_order_public(order)


@services_router.post(
    "/orders/guest/batch",
    response_model=GuestOrderBatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed multi-product guest order (server-calculated totals)",
)
async def submit_guest_order_batch(
    payload: GuestOrderBatchCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> GuestOrderBatchResponse:
    group_ref, orders, created = await create_guest_order_batch(session, payload)
    total_paise = sum(o.total_paise for o in orders)
    total_qty = sum(o.quantity for o in orders)
    settings: Settings = request.app.state.settings
    if created and settings.email_notifications_enabled:
        owner = await _owner_email(request, session)
        first = orders[0]
        background_tasks.add_task(
            notify_order_batch_submitted,
            settings,
            owner_email=owner,
            group_reference_no=group_ref,
            lines=[(o.order_no, o.product_name, o.quantity, o.total_paise, o.product_sku) for o in orders],
            total_paise=total_paise,
            customer_name=first.customer_name,
            customer_phone=first.customer_phone,
            customer_email=first.customer_email,
            delivery_address=first.delivery_address,
            notes=payload.notes,
        )
    return GuestOrderBatchResponse(
        group_reference_no=group_ref,
        total_paise=total_paise,
        total_quantity=total_qty,
        payment_method="GPAY",
        payment_status="PENDING_VERIFICATION",
        orders=[_to_order_public(o) for o in orders],
    )


@services_router.post(
    "/track",
    response_model=RepairPublicSummary | CctvPublicSummary | GuestOrderPublicSummary,
    summary="Track repair, CCTV, or order by reference number + matching phone",
)
async def track_request(
    payload: TrackLookupRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RepairPublicSummary | CctvPublicSummary | GuestOrderPublicSummary:
    ref = payload.reference_no.strip().upper()

    if ref.startswith("HT-REP-"):
        repair = (
            await session.execute(
                select(RepairRequest).options(selectinload(RepairRequest.history)).where(RepairRequest.ticket_no == ref)
            )
        ).scalar_one_or_none()
        if repair is None or not phones_match(repair.customer_phone, payload.phone):
            raise NotFoundError("No matching request found. Check your reference number and phone.")
        return _to_repair_public(repair)

    if ref.startswith("HT-CCTV-"):
        cctv = (
            await session.execute(
                select(CctvRequest).options(selectinload(CctvRequest.quotations)).where(CctvRequest.reference_no == ref)
            )
        ).scalar_one_or_none()
        if cctv is None or not phones_match(cctv.customer_phone, payload.phone):
            raise NotFoundError("No matching request found. Check your reference number and phone.")
        return _to_cctv_public(cctv)

    if ref.startswith("HT-ORD-"):
        order = (await session.execute(select(GuestOrder).where(GuestOrder.order_no == ref))).scalar_one_or_none()
        if order is not None:
            if not phones_match(order.customer_phone, payload.phone):
                raise NotFoundError("No matching request found. Check your reference number and phone.")
            return _to_order_public(order)

        if _ORDER_BATCH_REF_RE.fullmatch(ref):
            batch_orders = list(
                (
                    await session.execute(
                        select(GuestOrder)
                        .where(GuestOrder.order_no.like(f"{ref}-%"))
                        .order_by(GuestOrder.order_no.asc())
                    )
                )
                .scalars()
                .all()
            )
            if batch_orders and all(phones_match(o.customer_phone, payload.phone) for o in batch_orders):
                if len(batch_orders) == 1:
                    return _to_order_public(batch_orders[0])
                statuses = {o.status for o in batch_orders}
                if "PENDING" in statuses:
                    agg_status = "PENDING"
                elif statuses == {"CANCELLED"}:
                    agg_status = "CANCELLED"
                elif statuses == {"COMPLETED"}:
                    agg_status = "COMPLETED"
                else:
                    agg_status = next(o.status for o in batch_orders if o.status != "CANCELLED")

                pay_statuses = {o.payment_status for o in batch_orders}
                if pay_statuses == {"VERIFIED"}:
                    agg_payment = "VERIFIED"
                elif "PENDING_VERIFICATION" in pay_statuses:
                    agg_payment = "PENDING_VERIFICATION"
                else:
                    agg_payment = batch_orders[0].payment_status

                preview = ", ".join(f"{o.product_name} × {o.quantity}" for o in batch_orders[:2])
                extra = f" (+{len(batch_orders) - 2} more)" if len(batch_orders) > 2 else ""
                return GuestOrderPublicSummary(
                    reference_no=ref,
                    product_name=f"{len(batch_orders)} items: {preview}{extra}",
                    product_sku=f"{len(batch_orders)} ITEMS",
                    quantity=sum(o.quantity for o in batch_orders),
                    unit_price_paise=0,
                    total_paise=sum(o.total_paise for o in batch_orders),
                    status=agg_status,
                    payment_method=batch_orders[0].payment_method,
                    payment_status=agg_payment,
                    created_at=batch_orders[0].created_at,
                    updated_at=max(o.updated_at for o in batch_orders),
                )

        raise NotFoundError("No matching request found. Check your reference number and phone.")

    raise NotFoundError("No matching request found. Check your reference number and phone.")


@services_router.post(
    "/quotations/{quotation_id}/accept",
    response_model=QuotationResponse,
    summary="Guest accepts own CCTV quotation using reference number + matching phone",
)
async def accept_quotation(
    quotation_id: UUID,
    payload: QuotationAcceptRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> QuotationResponse:
    quote = await accept_quotation_guest(
        session,
        quotation_id=quotation_id,
        reference_no=payload.reference_no,
        phone=payload.phone,
    )
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_quotation_accepted,
            settings,
            owner_email=owner,
            reference_no=payload.reference_no.strip().upper(),
            quote_no=quote.quote_no,
            total_paise=quote.total_paise,
        )
    return _to_quote(quote)


# --- Staff / Admin operations endpoints ---


@staff_services_router.get("/repairs", response_model=list[RepairAdminResponse], summary="List repairs (staff/admin)")
async def staff_list_repairs(
    _user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[RepairAdminResponse]:
    return [_to_repair_admin(r) for r in await list_repairs(session, limit=limit, offset=offset)]


@staff_services_router.patch(
    "/repairs/{repair_id}/status",
    response_model=RepairAdminResponse,
    summary="Update repair status with validated transition (staff/admin)",
)
async def staff_update_repair_status(
    repair_id: UUID,
    payload: RepairStatusUpdateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RepairAdminResponse:
    repair = await update_repair_status(
        session,
        repair_id=repair_id,
        new_status=payload.status,
        note=payload.note,
        is_public=payload.is_public,
        actor_id=user.user_id,
        request_id=request_id_ctx.get(),
    )
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled and payload.is_public and repair.customer_email:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_repair_status_updated,
            settings,
            owner_email=owner,
            ticket_no=repair.ticket_no,
            device_label=f"{repair.device_type.replace('_', ' ')} — {repair.brand} {repair.model}",
            new_status=repair.status,
            note=payload.note,
            customer_email=repair.customer_email,
        )
    return _to_repair_admin(repair)


@staff_services_router.get(
    "/cctv-requests",
    response_model=list[CctvAdminResponse],
    summary="List CCTV requests (staff/admin)",
)
async def staff_list_cctv(
    _user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[CctvAdminResponse]:
    return [_to_cctv_admin(c) for c in await list_cctv_requests(session, limit=limit, offset=offset)]


@staff_services_router.patch(
    "/cctv-requests/{cctv_id}/status",
    response_model=CctvAdminResponse,
    summary="Update CCTV request status (staff/admin)",
)
async def staff_update_cctv_status(
    cctv_id: UUID,
    payload: CctvStatusUpdateRequest,
    user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CctvAdminResponse:
    cctv = await update_cctv_status(
        session,
        cctv_id=cctv_id,
        new_status=payload.status,
        actor_id=user.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_cctv_admin(cctv)


@staff_services_router.post(
    "/cctv-requests/{cctv_id}/quotation",
    response_model=QuotationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create quotation for CCTV request (staff/admin)",
)
async def staff_create_quotation(
    cctv_id: UUID,
    payload: QuotationCreateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> QuotationResponse:
    quote = await create_quotation(
        session,
        cctv_id=cctv_id,
        items=payload.items,
        notes=payload.notes,
        actor_id=user.user_id,
        request_id=request_id_ctx.get(),
    )
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled:
        cctv = (await session.execute(select(CctvRequest).where(CctvRequest.id == cctv_id))).scalar_one_or_none()
        if cctv is not None and cctv.customer_email:
            owner = await _owner_email(request, session)
            background_tasks.add_task(
                notify_quotation_sent,
                settings,
                owner_email=owner,
                reference_no=cctv.reference_no,
                quote_no=quote.quote_no,
                total_paise=quote.total_paise,
                customer_email=cctv.customer_email,
            )
    return _to_quote(quote)


@staff_services_router.get(
    "/orders",
    response_model=list[GuestOrderAdminResponse],
    summary="List confirmed guest orders (staff/admin)",
)
async def staff_list_orders(
    _user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[GuestOrderAdminResponse]:
    return [_to_order_admin(o) for o in await list_guest_orders(session, limit=limit, offset=offset)]


@staff_services_router.patch(
    "/orders/{order_id}/status",
    response_model=GuestOrderAdminResponse,
    summary="Update guest order status (staff/admin)",
)
async def staff_update_order_status(
    order_id: UUID,
    payload: OrderStatusUpdateRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> GuestOrderAdminResponse:
    order = await update_guest_order_status(
        session,
        order_id=order_id,
        new_status=payload.status,
        actor_id=user.user_id,
        request_id=request_id_ctx.get(),
    )
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled and order.customer_email:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_order_updated,
            settings,
            owner_email=owner,
            order_no=order.order_no,
            product_name=order.product_name,
            order_status=order.status,
            payment_status=order.payment_status,
            customer_email=order.customer_email,
        )
    return _to_order_admin(order)


@staff_services_router.patch(
    "/orders/{order_id}/payment",
    response_model=GuestOrderAdminResponse,
    summary="Verify GPay payment status for a guest order (staff/admin, audited)",
)
async def staff_verify_order_payment(
    order_id: UUID,
    payload: OrderPaymentVerifyRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    user: Annotated[AuthorizedUser, Depends(require_staff_or_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> GuestOrderAdminResponse:
    order = await verify_guest_order_payment(
        session,
        order_id=order_id,
        payment_status=payload.payment_status,
        gpay_utr=payload.gpay_utr,
        actor_id=user.user_id,
        request_id=request_id_ctx.get(),
    )
    settings: Settings = request.app.state.settings
    if settings.email_notifications_enabled and order.customer_email:
        owner = await _owner_email(request, session)
        background_tasks.add_task(
            notify_order_updated,
            settings,
            owner_email=owner,
            order_no=order.order_no,
            product_name=order.product_name,
            order_status=order.status,
            payment_status=order.payment_status,
            customer_email=order.customer_email,
        )
    return _to_order_admin(order)
