"""ADMIN-only reporting dashboard API and formula-safe CSV exports."""

import csv
import io
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_ctx
from app.modules.auth.deps import get_db_session, require_admin
from app.modules.auth.service import AuthorizedUser, record_audit_log
from app.modules.catalog.models import Product
from app.modules.reports.schemas import OrderReportRow, ReportsSummaryResponse, TopProductRow
from app.modules.services.models import CctvRequest, GuestOrder, RepairRequest

reports_router = APIRouter(prefix="/admin/reports", tags=["admin-reports"])

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")
_CLOSED_REPAIR_STATUSES = ("COMPLETED", "CANCELLED")


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection (CWE-1236) including leading whitespace."""
    if value is None:
        return ""
    text = str(value)
    if text and (text[0] in _CSV_FORMULA_PREFIXES or text.lstrip(" ")[:1] in _CSV_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def _paise_to_inr_str(paise: int) -> str:
    return f"{paise / 100:.2f}"


def _dt_range(from_date: date | None, to_date: date | None) -> tuple[datetime | None, datetime | None]:
    start = datetime.combine(from_date, time.min, tzinfo=UTC) if from_date else None
    end = datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=UTC) if to_date else None
    return start, end


def _build_csv_response(filename: str, headers: list[str], rows: list[list[Any]]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([sanitize_csv_cell(col) for col in row])
    # Prefix UTF-8 BOM so Microsoft Excel opens INR symbols and Tamil/Unicode text cleanly.
    payload = ("\ufeff" + buffer.getvalue()).encode("utf-8")
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


def _to_order_row(order: GuestOrder) -> OrderReportRow:
    return OrderReportRow(
        id=order.id,
        order_no=order.order_no,
        customer_name=order.customer_name,
        customer_phone=order.customer_phone,
        customer_email=order.customer_email,
        delivery_address=order.delivery_address,
        product_name=order.product_name,
        product_sku=order.product_sku,
        quantity=order.quantity,
        unit_price_paise=order.unit_price_paise,
        total_paise=order.total_paise,
        status=order.status,
        payment_method=order.payment_method,
        payment_status=order.payment_status,
        gpay_utr=order.gpay_utr,
        payment_verified_at=order.payment_verified_at,
        created_at=order.created_at,
    )


def _apply_date_filters(
    column: Any,
    start: datetime | None,
    end: datetime | None,
) -> list[ColumnElement[bool]]:
    clauses: list[ColumnElement[bool]] = []
    if start is not None:
        clauses.append(column >= start)
    if end is not None:
        clauses.append(column < end)
    return clauses


@reports_router.get(
    "/summary",
    response_model=ReportsSummaryResponse,
    summary="Get live shop analytics and customer/product summary (ADMIN only)",
)
async def get_reports_summary(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> ReportsSummaryResponse:
    start, end = _dt_range(from_date, to_date)
    order_filters = _apply_date_filters(GuestOrder.created_at, start, end)
    repair_filters = _apply_date_filters(RepairRequest.created_at, start, end)
    cctv_filters = _apply_date_filters(CctvRequest.created_at, start, end)

    orders = list(
        (await session.execute(select(GuestOrder).where(*order_filters).order_by(GuestOrder.created_at.desc())))
        .scalars()
        .all()
    )
    repairs = list((await session.execute(select(RepairRequest).where(*repair_filters))).scalars().all())
    cctvs = list((await session.execute(select(CctvRequest).where(*cctv_filters))).scalars().all())

    total_products = int(
        (
            await session.execute(select(func.count()).select_from(Product).where(Product.is_archived.is_(False)))
        ).scalar_one()
    )
    low_stock_products = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Product)
                .where(
                    Product.is_archived.is_(False),
                    Product.track_inventory.is_(True),
                    (Product.stock_quantity - Product.reserved_quantity) <= 5,
                )
            )
        ).scalar_one()
    )

    verified_orders = 0
    pending_orders = 0
    verified_rev = 0
    pending_rev = 0
    unique_phones: set[str] = set()
    product_stats: dict[str, dict[str, Any]] = {}

    for o in orders:
        unique_phones.add("".join(ch for ch in o.customer_phone if ch.isdigit())[-10:])
        if o.payment_status == "VERIFIED":
            verified_orders += 1
            verified_rev += o.total_paise
        elif o.payment_status == "PENDING_VERIFICATION" and o.status != "CANCELLED":
            pending_orders += 1
            pending_rev += o.total_paise

        if o.status != "CANCELLED":
            stat = product_stats.setdefault(
                o.product_sku,
                {
                    "product_name": o.product_name,
                    "product_sku": o.product_sku,
                    "units_sold": 0,
                    "orders_count": 0,
                    "total_paise": 0,
                },
            )
            stat["units_sold"] += o.quantity
            stat["orders_count"] += 1
            stat["total_paise"] += o.total_paise

    open_repairs = 0
    for r in repairs:
        unique_phones.add("".join(ch for ch in r.customer_phone if ch.isdigit())[-10:])
        if r.status not in _CLOSED_REPAIR_STATUSES:
            open_repairs += 1

    for c in cctvs:
        unique_phones.add("".join(ch for ch in c.customer_phone if ch.isdigit())[-10:])

    unique_phones.discard("")

    top_products = [
        TopProductRow(**row)
        for row in sorted(product_stats.values(), key=lambda x: int(x["total_paise"]), reverse=True)[:10]
    ]

    return ReportsSummaryResponse(
        total_orders=len(orders),
        verified_orders=verified_orders,
        pending_verification_orders=pending_orders,
        verified_revenue_paise=verified_rev,
        pending_revenue_paise=pending_rev,
        unique_customers=len(unique_phones),
        total_repairs=len(repairs),
        open_repairs=open_repairs,
        total_cctv_requests=len(cctvs),
        total_products=total_products,
        low_stock_products=low_stock_products,
        top_products=top_products,
        recent_orders=[_to_order_row(o) for o in orders[:15]],
    )


@reports_router.get(
    "/export/orders.csv",
    summary="Download customer orders & purchased products report as CSV (ADMIN only)",
)
async def export_orders_csv(
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
    payment_status: Annotated[str | None, Query(max_length=32)] = None,
) -> Response:
    start, end = _dt_range(from_date, to_date)
    filters = _apply_date_filters(GuestOrder.created_at, start, end)
    if payment_status:
        filters.append(GuestOrder.payment_status == payment_status)

    orders = list(
        (await session.execute(select(GuestOrder).where(*filters).order_by(GuestOrder.created_at.desc())))
        .scalars()
        .all()
    )

    record_audit_log(
        session,
        actor_id=admin.user_id,
        action="report.exported",
        entity_type="report",
        entity_id="orders.csv",
        summary=f"Exported orders CSV ({len(orders)} row(s))",
        metadata={"row_count": len(orders)},
        request_id=request_id_ctx.get(),
    )
    await session.commit()

    headers = [
        "Order Ref",
        "Order Date (UTC)",
        "Customer Name",
        "Phone",
        "Email",
        "Delivery Address",
        "Product Name",
        "SKU",
        "Quantity",
        "Unit Price (INR)",
        "Total (INR)",
        "Order Status",
        "Payment Method",
        "Payment Status",
        "GPay UTR",
        "Payment Verified At (UTC)",
        "Notes",
    ]
    rows = [
        [
            o.order_no,
            o.created_at.isoformat(),
            o.customer_name,
            o.customer_phone,
            o.customer_email or "",
            o.delivery_address,
            o.product_name,
            o.product_sku,
            o.quantity,
            _paise_to_inr_str(o.unit_price_paise),
            _paise_to_inr_str(o.total_paise),
            o.status,
            o.payment_method,
            o.payment_status,
            o.gpay_utr or "",
            o.payment_verified_at.isoformat() if o.payment_verified_at else "",
            o.notes or "",
        ]
        for o in orders
    ]
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return _build_csv_response(f"hitech-orders-report-{stamp}.csv", headers, rows)


@reports_router.get(
    "/export/customers.csv",
    summary="Download unique customer summary with purchased products as CSV (ADMIN only)",
)
async def export_customers_csv(
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> Response:
    start, end = _dt_range(from_date, to_date)
    orders = list(
        (await session.execute(select(GuestOrder).where(*_apply_date_filters(GuestOrder.created_at, start, end))))
        .scalars()
        .all()
    )
    repairs = list(
        (await session.execute(select(RepairRequest).where(*_apply_date_filters(RepairRequest.created_at, start, end))))
        .scalars()
        .all()
    )
    cctvs = list(
        (await session.execute(select(CctvRequest).where(*_apply_date_filters(CctvRequest.created_at, start, end))))
        .scalars()
        .all()
    )

    customers: dict[str, dict[str, Any]] = {}

    def _get_entry(name: str, phone: str, email: str | None, when: datetime) -> dict[str, Any]:
        key = "".join(ch for ch in phone if ch.isdigit())[-10:] or phone.strip()
        entry = customers.get(key)
        if entry is None:
            entry = {
                "name": name,
                "phone": phone,
                "email": email or "",
                "orders_count": 0,
                "verified_spend_paise": 0,
                "products": [],
                "repairs_count": 0,
                "cctv_count": 0,
                "last_activity": when,
            }
            customers[key] = entry
        else:
            if not entry["email"] and email:
                entry["email"] = email
            if when > entry["last_activity"]:
                entry["last_activity"] = when
                entry["name"] = name
        return entry

    for o in orders:
        entry = _get_entry(o.customer_name, o.customer_phone, o.customer_email, o.created_at)
        entry["orders_count"] += 1
        entry["products"].append(f"{o.product_name} ({o.product_sku}) x{o.quantity}")
        if o.payment_status == "VERIFIED":
            entry["verified_spend_paise"] += o.total_paise

    for r in repairs:
        entry = _get_entry(r.customer_name, r.customer_phone, r.customer_email, r.created_at)
        entry["repairs_count"] += 1

    for c in cctvs:
        entry = _get_entry(c.customer_name, c.customer_phone, c.customer_email, c.created_at)
        entry["cctv_count"] += 1

    sorted_customers = sorted(customers.values(), key=lambda x: x["last_activity"], reverse=True)

    record_audit_log(
        session,
        actor_id=admin.user_id,
        action="report.exported",
        entity_type="report",
        entity_id="customers.csv",
        summary=f"Exported customers CSV ({len(sorted_customers)} row(s))",
        metadata={"row_count": len(sorted_customers)},
        request_id=request_id_ctx.get(),
    )
    await session.commit()

    headers = [
        "Customer Name",
        "Phone",
        "Email",
        "Orders Count",
        "Verified GPay Spend (INR)",
        "Products Purchased",
        "Repairs Count",
        "CCTV Inquiries Count",
        "Last Activity (UTC)",
    ]
    rows = [
        [
            c["name"],
            c["phone"],
            c["email"],
            c["orders_count"],
            _paise_to_inr_str(int(c["verified_spend_paise"])),
            "; ".join(c["products"]),
            c["repairs_count"],
            c["cctv_count"],
            c["last_activity"].isoformat(),
        ]
        for c in sorted_customers
    ]
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return _build_csv_response(f"hitech-customers-report-{stamp}.csv", headers, rows)


@reports_router.get(
    "/export/repairs.csv",
    summary="Download repair tickets report as CSV (ADMIN only)",
)
async def export_repairs_csv(
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> Response:
    start, end = _dt_range(from_date, to_date)
    repairs = list(
        (
            await session.execute(
                select(RepairRequest)
                .where(*_apply_date_filters(RepairRequest.created_at, start, end))
                .order_by(RepairRequest.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    record_audit_log(
        session,
        actor_id=admin.user_id,
        action="report.exported",
        entity_type="report",
        entity_id="repairs.csv",
        summary=f"Exported repairs CSV ({len(repairs)} row(s))",
        metadata={"row_count": len(repairs)},
        request_id=request_id_ctx.get(),
    )
    await session.commit()

    headers = [
        "Ticket No",
        "Date (UTC)",
        "Customer Name",
        "Phone",
        "Email",
        "Device Type",
        "Brand",
        "Model",
        "Issue Description",
        "Status",
    ]
    rows = [
        [
            r.ticket_no,
            r.created_at.isoformat(),
            r.customer_name,
            r.customer_phone,
            r.customer_email or "",
            r.device_type,
            r.brand,
            r.model,
            r.issue_description,
            r.status,
        ]
        for r in repairs
    ]
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return _build_csv_response(f"hitech-repairs-report-{stamp}.csv", headers, rows)


@reports_router.get(
    "/export/cctv.csv",
    summary="Download CCTV inquiries report as CSV (ADMIN only)",
)
async def export_cctv_csv(
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> Response:
    start, end = _dt_range(from_date, to_date)
    cctvs = list(
        (
            await session.execute(
                select(CctvRequest)
                .where(*_apply_date_filters(CctvRequest.created_at, start, end))
                .order_by(CctvRequest.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    record_audit_log(
        session,
        actor_id=admin.user_id,
        action="report.exported",
        entity_type="report",
        entity_id="cctv.csv",
        summary=f"Exported CCTV CSV ({len(cctvs)} row(s))",
        metadata={"row_count": len(cctvs)},
        request_id=request_id_ctx.get(),
    )
    await session.commit()

    headers = [
        "Reference No",
        "Date (UTC)",
        "Customer Name",
        "Phone",
        "Email",
        "Property Type",
        "Cameras",
        "City / Area",
        "Site Address",
        "Notes",
        "Status",
    ]
    rows = [
        [
            c.reference_no,
            c.created_at.isoformat(),
            c.customer_name,
            c.customer_phone,
            c.customer_email or "",
            c.property_type,
            c.camera_count,
            c.site_city_area,
            c.site_address,
            c.notes or "",
            c.status,
        ]
        for c in cctvs
    ]
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return _build_csv_response(f"hitech-cctv-report-{stamp}.csv", headers, rows)
