"""Public guest booking/order/tracking routes and STAFF/ADMIN operational endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError
from app.core.logging import request_id_ctx
from app.modules.auth.deps import get_db_session, require_staff_or_admin
from app.modules.auth.service import AuthorizedUser
from app.modules.services.models import CctvRequest, GuestOrder, Quotation, RepairRequest
from app.modules.services.schemas import (
    CctvAdminResponse,
    CctvCreateRequest,
    CctvPublicSummary,
    CctvStatusUpdateRequest,
    GuestOrderAdminResponse,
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

services_router = APIRouter(tags=["guest-services"])
staff_services_router = APIRouter(prefix="/staff", tags=["staff-operations"])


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


@services_router.post(
    "/repairs",
    response_model=RepairPublicSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed guest repair booking",
)
async def submit_repair(
    payload: RepairCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RepairPublicSummary:
    repair = await create_repair_request(session, payload)
    return _to_repair_public(repair)


@services_router.post(
    "/cctv-requests",
    response_model=CctvPublicSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed guest CCTV quotation inquiry",
)
async def submit_cctv_request(
    payload: CctvCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CctvPublicSummary:
    cctv = await create_cctv_request(session, payload)
    return _to_cctv_public(cctv)


@services_router.post(
    "/orders/guest",
    response_model=GuestOrderPublicSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Submit confirmed guest product order request (server-calculated price)",
)
async def submit_guest_order(
    payload: GuestOrderCreateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> GuestOrderPublicSummary:
    order = await create_guest_order(session, payload)
    return _to_order_public(order)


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
        if order is None or not phones_match(order.customer_phone, payload.phone):
            raise NotFoundError("No matching request found. Check your reference number and phone.")
        return _to_order_public(order)

    raise NotFoundError("No matching request found. Check your reference number and phone.")


@services_router.post(
    "/quotations/{quotation_id}/accept",
    response_model=QuotationResponse,
    summary="Guest accepts own CCTV quotation using reference number + matching phone",
)
async def accept_quotation(
    quotation_id: UUID,
    payload: QuotationAcceptRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> QuotationResponse:
    quote = await accept_quotation_guest(
        session,
        quotation_id=quotation_id,
        reference_no=payload.reference_no,
        phone=payload.phone,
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
    return _to_order_admin(order)


@staff_services_router.patch(
    "/orders/{order_id}/payment",
    response_model=GuestOrderAdminResponse,
    summary="Verify GPay payment status for a guest order (staff/admin, audited)",
)
async def staff_verify_order_payment(
    order_id: UUID,
    payload: OrderPaymentVerifyRequest,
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
    return _to_order_admin(order)
