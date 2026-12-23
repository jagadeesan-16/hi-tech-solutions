"""Deterministic unified internal assistant engine over live HI-Tech Solutions PostgreSQL tables.

Strictly 100% free tier, zero external APIs, zero raw SQL, zero hallucinated data.
Whatever an ADMIN asks, it checks:
1. Exact reference numbers (HT-REP-..., HT-CCTV-..., HT-ORD-..., HT-QT-...)
2. Customer 10-digit phone numbers across repairs, CCTV requests, and guest orders
3. Built-in live reports & operational playbooks
4. Unified search across knowledge_documents (PostgreSQL FTS), products, repairs, CCTV, and guest orders
"""

import re
from typing import Literal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError
from app.modules.assistant.models import KnowledgeDocument
from app.modules.assistant.schemas import (
    AssistantMetric,
    AssistantResponse,
    AssistantRow,
    KnowledgeCreateRequest,
    KnowledgeUpdateRequest,
)
from app.modules.auth.models import AuditLog
from app.modules.auth.service import record_audit_log
from app.modules.catalog.models import Category, Product
from app.modules.services.models import CctvRequest, GuestOrder, Quotation, RepairRequest

Intent = Literal[
    "ref_lookup",
    "phone_lookup",
    "summary",
    "low_stock",
    "repairs",
    "orders",
    "cctv",
    "audit",
    "search_product",
    "guide_product_upload",
    "guide_image_upload",
    "guide_stock",
    "guide_repairs",
    "guide_cctv",
    "guide_security",
    "unified_search",
]

DEFAULT_SUGGESTIONS = [
    "Show business summary",
    "Low stock items",
    "Open repair tickets",
    "Pending guest orders",
    "How to upload a product",
    "Image upload rules",
]

_REF_PATTERN = re.compile(r"\b(HT-(?:REP|CCTV|ORD|QT)-[A-Z0-9]{4,16})\b", re.IGNORECASE)
_PHONE_PATTERN = re.compile(r"(?:\+?91[\s-]?)?([6-9]\d{4}[\s-]?\d{5})\b")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "about",
        "what",
        "when",
        "where",
        "which",
        "who",
        "show",
        "give",
        "tell",
        "check",
        "list",
        "all",
        "get",
        "me",
        "my",
        "is",
        "are",
        "was",
        "were",
        "have",
        "has",
        "any",
        "this",
        "that",
        "from",
        "into",
        "please",
        "price",
        "cost",
        "detail",
        "details",
        "info",
        "information",
        "status",
        "of",
        "in",
        "on",
        "to",
        "a",
        "an",
        "do",
        "does",
        "can",
        "i",
    }
)


def _format_inr(paise: int) -> str:
    return f"₹{paise / 100:,.2f}"


def _extract_search_tokens(message: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9_-]{2,}", message.lower())
    filtered = [w for w in words if w not in _STOPWORDS]
    # Preserve order while deduplicating, capped at 5 tokens for fast queries.
    seen: set[str] = set()
    tokens: list[str] = []
    for w in filtered or words:
        if w not in seen:
            seen.add(w)
            tokens.append(w)
        if len(tokens) == 5:
            break
    return tokens


def classify_intent(message: str) -> tuple[Intent, str | None]:
    """Classify an admin question deterministically."""
    raw = message.strip()
    text = re.sub(r"\s+", " ", raw.lower())

    # 1. Exact ticket / order / CCTV / quotation reference
    ref_match = _REF_PATTERN.search(raw)
    if ref_match:
        return "ref_lookup", ref_match.group(1).upper()

    # 2. Customer phone lookup (10-digit Indian mobile)
    phone_match = _PHONE_PATTERN.search(raw)
    if phone_match:
        digits = re.sub(r"\D+", "", phone_match.group(1))
        if len(digits) == 10:
            return "phone_lookup", digits

    # 3. Explicit product search prefix
    search_match = re.match(r"^(?:find|search|lookup|look up)\s+(?:product\s+)?(.+)$", text)
    if search_match:
        term = search_match.group(1).strip()
        if term:
            return "search_product", term[:80]

    # 4. Operational guides & instructions
    asks_how = bool(re.search(r"\b(how|guide|step|steps|instruction|instructions|rule|rules|format|limit|max)\b", text))
    if asks_how:
        if any(k in text for k in ("image", "photo", "picture", "upload image", "webp", "png", "jpeg", "jpg")):
            return "guide_image_upload", None
        if any(k in text for k in ("product", "upload", "add item", "catalog", "sku", "price", "publish")):
            return "guide_product_upload", None
        if any(k in text for k in ("stock", "inventory", "restock", "quantity", "adjust")):
            return "guide_stock", None
        if any(k in text for k in ("repair", "ticket", "status")):
            return "guide_repairs", None
        if any(k in text for k in ("cctv", "quote", "quotation")):
            return "guide_cctv", None
        if any(k in text for k in ("admin", "staff", "role", "security", "password", "session", "grant")):
            return "guide_security", None

    # 5. Built-in live reports
    if any(k in text for k in ("low stock", "out of stock", "restock", "running low", "inventory alert", "shortage")):
        return "low_stock", None
    if any(k in text for k in ("audit", "activity", "who changed", "recent log")):
        return "audit", None
    if any(k in text for k in ("open repair", "pending repair", "repair ticket", "all repair")):
        return "repairs", None
    if any(k in text for k in ("pending order", "guest order", "all order", "revenue", "sales", "total order")):
        return "orders", None
    if any(k in text for k in ("cctv inquir", "all cctv", "open cctv", "pending quote", "all quote")):
        return "cctv", None
    if any(k in text for k in ("summary", "report", "overview", "dashboard", "stats", "today", "kpi")):
        return "summary", None
    if text in {"help", "hi", "hello", "hey"}:
        return "unified_search", None

    # 6. Everything else triggers unified cross-table search (knowledge + products + repairs + CCTV + orders)
    return "unified_search", raw[:120]


async def _lookup_reference(session: AsyncSession, ref: str) -> AssistantResponse:
    if ref.startswith("HT-REP-"):
        repair = (
            await session.execute(
                select(RepairRequest).options(selectinload(RepairRequest.history)).where(RepairRequest.ticket_no == ref)
            )
        ).scalar_one_or_none()
        if repair is None:
            return AssistantResponse(
                intent="ref_lookup",
                title=f"Reference Not Found: {ref}",
                answer=f"No repair ticket matched {ref}.",
                suggestions=DEFAULT_SUGGESTIONS,
            )
        rows = [
            AssistantRow(
                title=f"{h.to_status.replace('_', ' ')} ({'Public' if h.is_public else 'Internal'})",
                subtitle=f"{h.note or 'Status updated'} — {h.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
            )
            for h in repair.history
        ]
        return AssistantResponse(
            intent="ref_lookup",
            title=f"Repair Ticket: {repair.ticket_no}",
            answer=(
                f"{repair.device_type} — {repair.brand} {repair.model} | "
                f"Customer: {repair.customer_name} ({repair.customer_phone}) | "
                f"Issue: {repair.issue_description}"
            ),
            metrics=[
                AssistantMetric(label="Status", value=repair.status.replace("_", " ")),
                AssistantMetric(label="Device", value=repair.device_type),
                AssistantMetric(label="Customer", value=repair.customer_name),
                AssistantMetric(label="History Entries", value=str(len(repair.history))),
            ],
            rows=rows,
            suggestions=["Open repair tickets", "Show business summary"],
        )

    if ref.startswith("HT-ORD-"):
        order = (await session.execute(select(GuestOrder).where(GuestOrder.order_no == ref))).scalar_one_or_none()
        if order is None:
            return AssistantResponse(
                intent="ref_lookup",
                title=f"Reference Not Found: {ref}",
                answer=f"No guest order matched {ref}.",
                suggestions=DEFAULT_SUGGESTIONS,
            )
        return AssistantResponse(
            intent="ref_lookup",
            title=f"Guest Order: {order.order_no}",
            answer=(
                f"{order.quantity} × {order.product_name} ({order.product_sku}) | "
                f"Customer: {order.customer_name} ({order.customer_phone}) | "
                f"Address: {order.delivery_address}"
            ),
            metrics=[
                AssistantMetric(label="Status", value=order.status),
                AssistantMetric(label="Quantity", value=str(order.quantity)),
                AssistantMetric(label="Unit Price", value=_format_inr(order.unit_price_paise)),
                AssistantMetric(label="Total", value=_format_inr(order.total_paise)),
            ],
            suggestions=["Pending guest orders", "Show business summary"],
        )

    if ref.startswith("HT-CCTV-"):
        cctv = (
            await session.execute(
                select(CctvRequest).options(selectinload(CctvRequest.quotations)).where(CctvRequest.reference_no == ref)
            )
        ).scalar_one_or_none()
        if cctv is None:
            return AssistantResponse(
                intent="ref_lookup",
                title=f"Reference Not Found: {ref}",
                answer=f"No CCTV request matched {ref}.",
                suggestions=DEFAULT_SUGGESTIONS,
            )
        rows = [
            AssistantRow(
                title=f"{q.quote_no} — {_format_inr(q.total_paise)}",
                subtitle=q.notes or "Quotation issued",
                badge=q.status,
            )
            for q in cctv.quotations
        ]
        return AssistantResponse(
            intent="ref_lookup",
            title=f"CCTV Request: {cctv.reference_no}",
            answer=(
                f"{cctv.property_type} ({cctv.camera_count} cameras) | "
                f"Customer: {cctv.customer_name} ({cctv.customer_phone}) | "
                f"Site: {cctv.site_address} ({cctv.site_city_area})"
            ),
            metrics=[
                AssistantMetric(label="Status", value=cctv.status.replace("_", " ")),
                AssistantMetric(label="Cameras", value=str(cctv.camera_count)),
                AssistantMetric(label="Property", value=cctv.property_type),
                AssistantMetric(label="Quotations", value=str(len(cctv.quotations))),
            ],
            rows=rows,
            suggestions=["CCTV inquiries", "Show business summary"],
        )

    quote = (
        await session.execute(
            select(Quotation).options(selectinload(Quotation.cctv_request)).where(Quotation.quote_no == ref)
        )
    ).scalar_one_or_none()
    if quote is None:
        return AssistantResponse(
            intent="ref_lookup",
            title=f"Reference Not Found: {ref}",
            answer=f"No quotation matched {ref}.",
            suggestions=DEFAULT_SUGGESTIONS,
        )
    return AssistantResponse(
        intent="ref_lookup",
        title=f"Quotation: {quote.quote_no}",
        answer=f"Linked to {quote.cctv_request.reference_no} — Total: {_format_inr(quote.total_paise)}.",
        metrics=[
            AssistantMetric(label="Status", value=quote.status),
            AssistantMetric(label="Total", value=_format_inr(quote.total_paise)),
        ],
        rows=[
            AssistantRow(
                title=f"{it.get('description', 'Item')} × {it.get('quantity', 1)}",
                subtitle=_format_inr(int(it.get("quantity", 1)) * int(it.get("unit_price_paise", 0))),
            )
            for it in quote.items_json
        ],
        suggestions=["CCTV inquiries", "Show business summary"],
    )


async def _lookup_phone(session: AsyncSession, phone10: str) -> AssistantResponse:
    repairs = list(
        (
            await session.execute(
                select(RepairRequest)
                .where(RepairRequest.customer_phone == phone10)
                .order_by(RepairRequest.created_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    orders = list(
        (
            await session.execute(
                select(GuestOrder)
                .where(GuestOrder.customer_phone == phone10)
                .order_by(GuestOrder.created_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    cctvs = list(
        (
            await session.execute(
                select(CctvRequest)
                .where(CctvRequest.customer_phone == phone10)
                .order_by(CctvRequest.created_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )

    rows: list[AssistantRow] = []
    for r in repairs:
        rows.append(
            AssistantRow(
                title=f"[Repair] {r.ticket_no} — {r.brand} {r.model}",
                subtitle=f"{r.customer_name} • {r.issue_description[:100]}",
                badge=r.status.replace("_", " "),
            )
        )
    for o in orders:
        rows.append(
            AssistantRow(
                title=f"[Order] {o.order_no} — {o.product_name} × {o.quantity}",
                subtitle=f"{o.customer_name} • {_format_inr(o.total_paise)}",
                badge=o.status,
            )
        )
    for c in cctvs:
        rows.append(
            AssistantRow(
                title=f"[CCTV] {c.reference_no} — {c.property_type} ({c.camera_count} cams)",
                subtitle=f"{c.customer_name} • {c.site_city_area}",
                badge=c.status.replace("_", " "),
            )
        )

    if not rows:
        return AssistantResponse(
            intent="phone_lookup",
            title=f"Customer Lookup: {phone10}",
            answer=f"No repairs, orders, or CCTV requests found for phone ending in {phone10[-4:]}.",
            suggestions=DEFAULT_SUGGESTIONS,
        )

    return AssistantResponse(
        intent="phone_lookup",
        title=f"Customer History: {phone10}",
        answer=(
            f"Found {len(rows)} record(s) across repairs ({len(repairs)}), "
            f"orders ({len(orders)}), and CCTV ({len(cctvs)})."
        ),
        metrics=[
            AssistantMetric(label="Repairs", value=str(len(repairs))),
            AssistantMetric(label="Orders", value=str(len(orders))),
            AssistantMetric(label="CCTV Requests", value=str(len(cctvs))),
            AssistantMetric(label="Total Records", value=str(len(rows))),
        ],
        rows=rows,
        suggestions=DEFAULT_SUGGESTIONS,
    )


async def _build_summary(session: AsyncSession) -> AssistantResponse:
    cat_count = int((await session.execute(select(func.count()).select_from(Category))).scalar_one())
    pub_products = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Product)
                .where(Product.is_published.is_(True), Product.is_archived.is_(False))
            )
        ).scalar_one()
    )
    draft_products = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Product)
                .where(Product.is_published.is_(False), Product.is_archived.is_(False))
            )
        ).scalar_one()
    )
    low_stock_count = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Product)
                .where(
                    Product.is_archived.is_(False),
                    Product.track_inventory.is_(True),
                    (Product.stock_quantity - Product.reserved_quantity) <= 3,
                )
            )
        ).scalar_one()
    )
    open_repairs = int(
        (
            await session.execute(
                select(func.count())
                .select_from(RepairRequest)
                .where(RepairRequest.status.notin_(["COMPLETED", "CANCELLED"]))
            )
        ).scalar_one()
    )
    open_cctv = int(
        (
            await session.execute(
                select(func.count())
                .select_from(CctvRequest)
                .where(CctvRequest.status.notin_(["COMPLETED", "CANCELLED", "DECLINED"]))
            )
        ).scalar_one()
    )
    total_quotes = int((await session.execute(select(func.count()).select_from(Quotation))).scalar_one())
    accepted_quotes = int(
        (
            await session.execute(select(func.count()).select_from(Quotation).where(Quotation.status == "ACCEPTED"))
        ).scalar_one()
    )
    total_orders = int((await session.execute(select(func.count()).select_from(GuestOrder))).scalar_one())
    order_value_paise = int(
        (
            await session.execute(
                select(func.coalesce(func.sum(GuestOrder.total_paise), 0)).where(GuestOrder.status != "CANCELLED")
            )
        ).scalar_one()
    )

    return AssistantResponse(
        intent="summary",
        title="Live Business Summary",
        answer=(
            f"You have {pub_products} published product(s) ({draft_products} draft) across {cat_count} "
            f"category(ies), {low_stock_count} low/out-of-stock item(s), {open_repairs} open repair(s), "
            f"{open_cctv} active CCTV inquiry(ies), and {total_orders} guest order(s) totaling "
            f"{_format_inr(order_value_paise)}."
        ),
        metrics=[
            AssistantMetric(label="Published Products", value=str(pub_products)),
            AssistantMetric(label="Draft Products", value=str(draft_products)),
            AssistantMetric(label="Low / Out of Stock", value=str(low_stock_count)),
            AssistantMetric(label="Open Repairs", value=str(open_repairs)),
            AssistantMetric(label="Active CCTV", value=str(open_cctv)),
            AssistantMetric(label="Quotes Accepted", value=f"{accepted_quotes} / {total_quotes}"),
            AssistantMetric(label="Guest Orders", value=str(total_orders)),
            AssistantMetric(label="Non-Cancelled Value", value=_format_inr(order_value_paise)),
        ],
        suggestions=DEFAULT_SUGGESTIONS,
    )


async def _build_low_stock(session: AsyncSession) -> AssistantResponse:
    stmt = (
        select(Product)
        .where(
            Product.is_archived.is_(False),
            Product.track_inventory.is_(True),
            (Product.stock_quantity - Product.reserved_quantity) <= 3,
        )
        .order_by((Product.stock_quantity - Product.reserved_quantity).asc(), Product.name.asc())
        .limit(20)
    )
    items = list((await session.execute(stmt)).scalars().all())
    if not items:
        return AssistantResponse(
            intent="low_stock",
            title="Inventory Health",
            answer="All active tracked products currently have more than 3 available units in stock.",
            suggestions=DEFAULT_SUGGESTIONS,
        )

    rows = [
        AssistantRow(
            title=f"{p.name} ({p.sku})",
            subtitle=(
                f"Total: {p.stock_quantity} | Reserved: {p.reserved_quantity} | Price: {_format_inr(p.price_paise)}"
            ),
            badge=f"{max(0, p.stock_quantity - p.reserved_quantity)} left",
        )
        for p in items
    ]
    return AssistantResponse(
        intent="low_stock",
        title="Low & Out-of-Stock Products",
        answer=(
            f"Found {len(items)} tracked product(s) with 3 or fewer available units. "
            "Open Admin → Products & Images → Stock to restock with a reason."
        ),
        rows=rows,
        suggestions=["How to adjust stock", "Show business summary", "How to upload a product"],
    )


async def _build_repairs(session: AsyncSession) -> AssistantResponse:
    stmt = (
        select(RepairRequest)
        .where(RepairRequest.status.notin_(["COMPLETED", "CANCELLED"]))
        .order_by(RepairRequest.created_at.desc())
        .limit(20)
    )
    items = list((await session.execute(stmt)).scalars().all())
    if not items:
        return AssistantResponse(
            intent="repairs",
            title="Open Repair Tickets",
            answer="There are no open repair tickets right now.",
            suggestions=DEFAULT_SUGGESTIONS,
        )

    rows = [
        AssistantRow(
            title=f"{r.ticket_no} — {r.brand} {r.model}",
            subtitle=f"{r.device_type} • {r.customer_name} • {r.issue_description[:80]}",
            badge=r.status.replace("_", " "),
        )
        for r in items
    ]
    return AssistantResponse(
        intent="repairs",
        title="Open Repair Tickets",
        answer=(
            f"Showing {len(items)} active repair ticket(s). Type any ticket number (e.g., HT-REP-...) for full history."
        ),
        rows=rows,
        suggestions=["Repair workflow guide", "Pending guest orders", "Show business summary"],
    )


async def _build_orders(session: AsyncSession) -> AssistantResponse:
    stmt = select(GuestOrder).order_by(GuestOrder.created_at.desc()).limit(20)
    items = list((await session.execute(stmt)).scalars().all())
    non_cancelled_total = int(
        (
            await session.execute(
                select(func.coalesce(func.sum(GuestOrder.total_paise), 0)).where(GuestOrder.status != "CANCELLED")
            )
        ).scalar_one()
    )
    if not items:
        return AssistantResponse(
            intent="orders",
            title="Guest Orders Report",
            answer="No guest orders have been submitted yet.",
            suggestions=DEFAULT_SUGGESTIONS,
        )

    rows = [
        AssistantRow(
            title=f"{o.order_no} — {o.product_name} × {o.quantity}",
            subtitle=f"{o.customer_name} • {_format_inr(o.total_paise)}",
            badge=o.status,
        )
        for o in items
    ]
    return AssistantResponse(
        intent="orders",
        title="Guest Orders Report",
        answer=(
            f"Showing latest {len(items)} order(s). "
            f"Total non-cancelled order value: {_format_inr(non_cancelled_total)}."
        ),
        metrics=[AssistantMetric(label="Non-Cancelled Value", value=_format_inr(non_cancelled_total))],
        rows=rows,
        suggestions=["Show business summary", "Low stock items", "Open repair tickets"],
    )


async def _build_cctv(session: AsyncSession) -> AssistantResponse:
    stmt = select(CctvRequest).order_by(CctvRequest.created_at.desc()).limit(20)
    items = list((await session.execute(stmt)).scalars().all())
    if not items:
        return AssistantResponse(
            intent="cctv",
            title="CCTV Inquiries & Quotations",
            answer="No CCTV installation inquiries have been submitted yet.",
            suggestions=DEFAULT_SUGGESTIONS,
        )

    rows = [
        AssistantRow(
            title=f"{c.reference_no} — {c.property_type} ({c.camera_count} cams)",
            subtitle=f"{c.customer_name} • {c.site_city_area}",
            badge=c.status.replace("_", " "),
        )
        for c in items
    ]
    return AssistantResponse(
        intent="cctv",
        title="CCTV Inquiries & Quotations",
        answer=(
            f"Showing latest {len(items)} CCTV inquiry(ies). "
            "Type any HT-CCTV-... reference for site details and quotations."
        ),
        rows=rows,
        suggestions=["CCTV quotation guide", "Show business summary", "Open repair tickets"],
    )


async def _build_audit(session: AsyncSession) -> AssistantResponse:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(15)
    items = list((await session.execute(stmt)).scalars().all())
    if not items:
        return AssistantResponse(
            intent="audit",
            title="Recent Audit Activity",
            answer="No audit log entries recorded yet.",
            suggestions=DEFAULT_SUGGESTIONS,
        )
    rows = [AssistantRow(title=e.action, subtitle=e.summary, badge=e.entity_type) for e in items]
    return AssistantResponse(
        intent="audit",
        title="Recent Audit Activity",
        answer=f"Showing latest {len(items)} security & admin audit event(s).",
        rows=rows,
        suggestions=["Show business summary", "Admin security guide"],
    )


async def _search_products(session: AsyncSession, term: str) -> AssistantResponse:
    pattern = f"%{term}%"
    stmt = (
        select(Product)
        .where(
            or_(
                Product.name.ilike(pattern),
                Product.sku.ilike(pattern),
                Product.compatibility.ilike(pattern),
                Product.description.ilike(pattern),
            )
        )
        .order_by(Product.created_at.desc())
        .limit(15)
    )
    items = list((await session.execute(stmt)).scalars().all())
    if not items:
        return AssistantResponse(
            intent="search_product",
            title=f"Product Search: {term}",
            answer=f"No products matched '{term}' in the internal catalog.",
            suggestions=["Show business summary", "How to upload a product", "Low stock items"],
        )
    rows = [
        AssistantRow(
            title=f"{p.name} ({p.sku})",
            subtitle=f"{_format_inr(p.price_paise)} • Stock: {p.stock_quantity} (reserved {p.reserved_quantity})",
            badge="Archived" if p.is_archived else ("Published" if p.is_published else "Draft"),
        )
        for p in items
    ]
    return AssistantResponse(
        intent="search_product",
        title=f"Product Search: {term}",
        answer=f"Found {len(items)} matching product(s) in PostgreSQL.",
        rows=rows,
        suggestions=DEFAULT_SUGGESTIONS,
    )


def _guide_response(intent: Intent) -> AssistantResponse:
    if intent == "guide_product_upload":
        return AssistantResponse(
            intent=intent,
            title="How to Upload a Product",
            answer="Follow these steps inside Admin → Products & Images (/admin/products):",
            rows=[
                AssistantRow(
                    title="1. Create a category",
                    subtitle="Add a category first (e.g., Cases, Chargers, Cables, Earphones).",
                ),
                AssistantRow(
                    title="2. Click Add Product",
                    subtitle="Enter Name, unique SKU, INR price, category, compatibility, and initial stock.",
                ),
                AssistantRow(
                    title="3. Save as Draft or Publish",
                    subtitle="Check 'Published' to show on /shop and 'Featured' to show on Home.",
                ),
                AssistantRow(
                    title="4. Upload photos",
                    subtitle="After saving, click Upload Image to attach JPEG, PNG, or WebP photos (max 5 MB).",
                ),
            ],
            suggestions=["Image upload rules", "How to adjust stock", "Show business summary"],
        )
    if intent == "guide_image_upload":
        return AssistantResponse(
            intent=intent,
            title="Product Image Upload Rules",
            answer="Images are validated server-side by magic bytes, not just filename extension.",
            rows=[
                AssistantRow(title="Allowed formats", subtitle="JPEG (.jpg), PNG (.png), and WebP (.webp) only."),
                AssistantRow(title="Blocked formats", subtitle="SVG, HTML, scripts, and executables are rejected."),
                AssistantRow(title="Max file size", subtitle="5 MB per image."),
                AssistantRow(title="Storage & safety", subtitle="UUID filenames served with nosniff header."),
            ],
            suggestions=["How to upload a product", "Show business summary"],
        )
    if intent == "guide_stock":
        return AssistantResponse(
            intent=intent,
            title="How to Adjust Inventory Safely",
            answer="Every stock change is row-locked atomically and recorded in inventory_movements + audit_logs.",
            rows=[
                AssistantRow(title="1. Open Admin → Products & Images", subtitle="Click Stock on the product row."),
                AssistantRow(title="2. Enter delta quantity", subtitle="Positive to restock, negative to deduct."),
                AssistantRow(title="3. Provide a reason", subtitle="Mandatory for audit trail."),
            ],
            suggestions=["Low stock items", "Recent audit log", "Show business summary"],
        )
    if intent == "guide_repairs":
        return AssistantResponse(
            intent=intent,
            title="Repair Workflow Guide",
            answer="Inspection-first policy: never promise a price or turnaround before physical inspection.",
            rows=[
                AssistantRow(
                    title="Allowed flow",
                    subtitle=(
                        "SUBMITTED → REVIEWING → ACCEPTED → SCHEDULED → IN_PROGRESS → "
                        "WAITING_FOR_PARTS → READY_FOR_PICKUP → COMPLETED (or CANCELLED)."
                    ),
                ),
                AssistantRow(title="Customer tracking", subtitle="Uncheck customer-visible for private staff notes."),
            ],
            suggestions=["Open repair tickets", "Show business summary"],
        )
    if intent == "guide_cctv":
        return AssistantResponse(
            intent=intent,
            title="CCTV & Quotation Guide",
            answer="A CCTV inquiry is not an order until the customer accepts the quotation on /track.",
            rows=[
                AssistantRow(title="1. Review inquiry", subtitle="Admin → Operations Console → CCTV & Quotes."),
                AssistantRow(title="2. Issue Quotation", subtitle="Totals are calculated server-side."),
                AssistantRow(title="3. Acceptance", subtitle="Customer verifies with HT-CCTV-... + phone on /track."),
            ],
            suggestions=["CCTV inquiries", "Show business summary"],
        )
    if intent == "guide_security":
        return AssistantResponse(
            intent=intent,
            title="Admin Access & Security Rules",
            answer="Public customers never log in. Only pre-created ADMIN/STAFF accounts can access /admin.",
            rows=[
                AssistantRow(title="Public signups OFF", subtitle="Keep signups, Google, and Phone OFF in Supabase."),
                AssistantRow(title="Session expiry", subtitle="Auto-expires after 30 minutes of inactivity."),
                AssistantRow(title="Role separation", subtitle="ADMIN only for products, stock, roles, and assistant."),
            ],
            suggestions=["Recent audit log", "Show business summary"],
        )
    return AssistantResponse(
        intent="help",
        title="Built-in Internal Assistant (100% Free Tier)",
        answer=(
            "Ask anything about your internal HI-Tech Solutions data: any product name/SKU, "
            "any ticket/order/CCTV reference (HT-REP-..., HT-ORD-..., HT-CCTV-...), a 10-digit customer phone, "
            "reports (summary, low stock, orders, repairs, CCTV, audit), or your Knowledge Base SOPs."
        ),
        suggestions=DEFAULT_SUGGESTIONS,
    )


async def _unified_search(session: AsyncSession, query_text: str) -> AssistantResponse:
    """Search knowledge_documents (FTS), products, repairs, CCTV, and guest orders in one shot."""
    tokens = _extract_search_tokens(query_text)
    if not tokens:
        return _guide_response("unified_search")

    rows: list[AssistantRow] = []

    # 1. Knowledge documents (PostgreSQL FTS + ILIKE)
    docs = await search_knowledge_docs(session, query_text)
    for d in docs[:6]:
        rows.append(
            AssistantRow(
                title=f"[Note] {d.title}",
                subtitle=d.content[:220] + ("…" if len(d.content) > 220 else ""),
                badge=d.category,
            )
        )

    # 2. Products across tokens
    prod_clauses = [
        or_(
            Product.name.ilike(f"%{t}%"),
            Product.sku.ilike(f"%{t}%"),
            Product.compatibility.ilike(f"%{t}%"),
            Product.description.ilike(f"%{t}%"),
        )
        for t in tokens
    ]
    products = list(
        (await session.execute(select(Product).where(or_(*prod_clauses)).order_by(Product.created_at.desc()).limit(8)))
        .scalars()
        .all()
    )
    for p in products:
        rows.append(
            AssistantRow(
                title=f"[Product] {p.name} ({p.sku})",
                subtitle=f"{_format_inr(p.price_paise)} • Stock: {p.stock_quantity} (reserved {p.reserved_quantity})",
                badge="Archived" if p.is_archived else ("Published" if p.is_published else "Draft"),
            )
        )

    # 3. Repair requests
    rep_clauses = [
        or_(
            RepairRequest.ticket_no.ilike(f"%{t}%"),
            RepairRequest.brand.ilike(f"%{t}%"),
            RepairRequest.model.ilike(f"%{t}%"),
            RepairRequest.issue_description.ilike(f"%{t}%"),
            RepairRequest.customer_name.ilike(f"%{t}%"),
        )
        for t in tokens
    ]
    repairs = list(
        (
            await session.execute(
                select(RepairRequest).where(or_(*rep_clauses)).order_by(RepairRequest.created_at.desc()).limit(6)
            )
        )
        .scalars()
        .all()
    )
    for r in repairs:
        rows.append(
            AssistantRow(
                title=f"[Repair] {r.ticket_no} — {r.brand} {r.model}",
                subtitle=f"{r.customer_name} • {r.issue_description[:100]}",
                badge=r.status.replace("_", " "),
            )
        )

    # 4. CCTV requests
    cctv_clauses = [
        or_(
            CctvRequest.reference_no.ilike(f"%{t}%"),
            CctvRequest.property_type.ilike(f"%{t}%"),
            CctvRequest.site_city_area.ilike(f"%{t}%"),
            CctvRequest.customer_name.ilike(f"%{t}%"),
            CctvRequest.notes.ilike(f"%{t}%"),
        )
        for t in tokens
    ]
    cctvs = list(
        (
            await session.execute(
                select(CctvRequest).where(or_(*cctv_clauses)).order_by(CctvRequest.created_at.desc()).limit(6)
            )
        )
        .scalars()
        .all()
    )
    for c in cctvs:
        rows.append(
            AssistantRow(
                title=f"[CCTV] {c.reference_no} — {c.property_type} ({c.camera_count} cams)",
                subtitle=f"{c.customer_name} • {c.site_city_area}",
                badge=c.status.replace("_", " "),
            )
        )

    # 5. Guest orders
    ord_clauses = [
        or_(
            GuestOrder.order_no.ilike(f"%{t}%"),
            GuestOrder.product_name.ilike(f"%{t}%"),
            GuestOrder.product_sku.ilike(f"%{t}%"),
            GuestOrder.customer_name.ilike(f"%{t}%"),
        )
        for t in tokens
    ]
    orders = list(
        (
            await session.execute(
                select(GuestOrder).where(or_(*ord_clauses)).order_by(GuestOrder.created_at.desc()).limit(6)
            )
        )
        .scalars()
        .all()
    )
    for o in orders:
        rows.append(
            AssistantRow(
                title=f"[Order] {o.order_no} — {o.product_name} × {o.quantity}",
                subtitle=f"{o.customer_name} • {_format_inr(o.total_paise)}",
                badge=o.status,
            )
        )

    if not rows:
        return AssistantResponse(
            intent="unified_search",
            title=f"No Internal Matches: {query_text}",
            answer=(
                f"Searched your Knowledge Base, products, repairs, CCTV inquiries, and guest orders for "
                f"'{query_text}' and found no matches. Add a note under Knowledge Base if you want me to "
                "remember this topic."
            ),
            suggestions=DEFAULT_SUGGESTIONS,
        )

    return AssistantResponse(
        intent="unified_search",
        title=f"Matches Across Internal Database ({len(rows)})",
        answer=f"Found {len(rows)} matching result(s) for '{query_text}' across your live PostgreSQL tables:",
        rows=rows,
        suggestions=DEFAULT_SUGGESTIONS,
    )


# --- Knowledge Base CRUD (ADMIN only, audited, auto-indexed by PostgreSQL GIN FTS) ---


async def list_knowledge_docs(session: AsyncSession) -> list[KnowledgeDocument]:
    stmt = select(KnowledgeDocument).order_by(KnowledgeDocument.updated_at.desc())
    return list((await session.execute(stmt)).scalars().all())


async def create_knowledge_doc(
    session: AsyncSession,
    *,
    payload: KnowledgeCreateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> KnowledgeDocument:
    doc = KnowledgeDocument(
        title=payload.title.strip(),
        category=payload.category,
        content=payload.content.strip(),
        tags=payload.tags.strip() if payload.tags else None,
        is_published=payload.is_published,
        updated_by=actor_id,
    )
    session.add(doc)
    await session.flush()
    record_audit_log(
        session,
        actor_id=actor_id,
        action="knowledge.created",
        entity_type="knowledge_document",
        entity_id=str(doc.id),
        summary=f"Created internal knowledge doc '{doc.title}' ({doc.category})",
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(doc)
    return doc


async def update_knowledge_doc(
    session: AsyncSession,
    *,
    doc_id: UUID,
    payload: KnowledgeUpdateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> KnowledgeDocument:
    doc = (await session.execute(select(KnowledgeDocument).where(KnowledgeDocument.id == doc_id))).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Knowledge document not found.")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(doc, field, value.strip() if isinstance(value, str) else value)
    doc.updated_by = actor_id
    record_audit_log(
        session,
        actor_id=actor_id,
        action="knowledge.updated",
        entity_type="knowledge_document",
        entity_id=str(doc.id),
        summary=f"Updated internal knowledge doc '{doc.title}'",
        metadata={"fields": sorted(updates.keys())},
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(doc)
    return doc


async def delete_knowledge_doc(
    session: AsyncSession,
    *,
    doc_id: UUID,
    actor_id: UUID,
    request_id: str | None = None,
) -> None:
    doc = (await session.execute(select(KnowledgeDocument).where(KnowledgeDocument.id == doc_id))).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Knowledge document not found.")
    title = doc.title
    await session.delete(doc)
    record_audit_log(
        session,
        actor_id=actor_id,
        action="knowledge.deleted",
        entity_type="knowledge_document",
        entity_id=str(doc_id),
        summary=f"Deleted internal knowledge doc '{title}'",
        request_id=request_id,
    )
    await session.commit()


async def search_knowledge_docs(session: AsyncSession, query_text: str) -> list[KnowledgeDocument]:
    """Search published knowledge_documents using PostgreSQL FTS with ILIKE fallback."""
    cleaned = query_text.strip()
    if not cleaned:
        return []

    document_vector = func.to_tsvector(
        "english",
        func.coalesce(KnowledgeDocument.title, "")
        + " "
        + func.coalesce(KnowledgeDocument.tags, "")
        + " "
        + func.coalesce(KnowledgeDocument.content, ""),
    )
    ts_query = func.plainto_tsquery("english", cleaned)
    rank = func.ts_rank(document_vector, ts_query)

    fts_stmt = (
        select(KnowledgeDocument)
        .where(KnowledgeDocument.is_published.is_(True), document_vector.op("@@")(ts_query))
        .order_by(rank.desc(), KnowledgeDocument.updated_at.desc())
        .limit(8)
    )
    hits = list((await session.execute(fts_stmt)).scalars().all())
    if hits:
        return hits

    pattern = f"%{cleaned[:80]}%"
    fallback_stmt = (
        select(KnowledgeDocument)
        .where(
            KnowledgeDocument.is_published.is_(True),
            or_(
                KnowledgeDocument.title.ilike(pattern),
                KnowledgeDocument.tags.ilike(pattern),
                KnowledgeDocument.content.ilike(pattern),
            ),
        )
        .order_by(KnowledgeDocument.updated_at.desc())
        .limit(8)
    )
    return list((await session.execute(fallback_stmt)).scalars().all())


async def answer_admin_query(session: AsyncSession, message: str) -> AssistantResponse:
    intent, arg = classify_intent(message)
    if intent == "ref_lookup" and arg:
        return await _lookup_reference(session, arg)
    if intent == "phone_lookup" and arg:
        return await _lookup_phone(session, arg)
    if intent == "summary":
        return await _build_summary(session)
    if intent == "low_stock":
        return await _build_low_stock(session)
    if intent == "repairs":
        return await _build_repairs(session)
    if intent == "orders":
        return await _build_orders(session)
    if intent == "cctv":
        return await _build_cctv(session)
    if intent == "audit":
        return await _build_audit(session)
    if intent == "search_product" and arg:
        return await _search_products(session, arg)
    if intent == "unified_search":
        if arg:
            return await _unified_search(session, arg)
        return _guide_response("unified_search")
    return _guide_response(intent)
