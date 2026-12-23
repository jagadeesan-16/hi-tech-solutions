"""Deterministic internal assistant engine over live HI-Tech Solutions PostgreSQL tables.

Strictly zero external APIs, zero raw SQL, zero hallucinated data.
All figures are computed from live parameterized SQLAlchemy queries.
"""

import re
from typing import Literal
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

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
    "help",
]

DEFAULT_SUGGESTIONS = [
    "Show business summary",
    "Low stock items",
    "Open repair tickets",
    "Pending guest orders",
    "How to upload a product",
    "Image upload rules",
]


def _format_inr(paise: int) -> str:
    rupees = paise / 100
    return f"₹{rupees:,.2f}"


def classify_intent(message: str) -> tuple[Intent, str | None]:
    """Classify an admin question deterministically using clear keyword rules."""
    text = re.sub(r"\s+", " ", message.strip().lower())

    search_match = re.match(r"^(?:find|search|lookup|look up)\s+(?:product\s+)?(.+)$", text)
    if search_match:
        term = search_match.group(1).strip()
        if term:
            return "search_product", term[:80]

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

    if any(k in text for k in ("low stock", "out of stock", "restock", "running low", "inventory alert", "shortage")):
        return "low_stock", None
    if any(k in text for k in ("audit", "activity", "history", "who changed", "recent log")):
        return "audit", None
    if any(k in text for k in ("repair", "ticket", "laptop repair", "mobile repair")):
        return "repairs", None
    if any(k in text for k in ("order", "revenue", "sales", "sold", "guest order")):
        return "orders", None
    if any(k in text for k in ("cctv", "quote", "quotation", "camera")):
        return "cctv", None
    if any(k in text for k in ("image", "photo", "picture")):
        return "guide_image_upload", None
    if any(k in text for k in ("summary", "report", "overview", "dashboard", "stats", "today", "kpi", "status")):
        return "summary", None
    if any(k in text for k in ("product", "upload", "add")):
        return "guide_product_upload", None
    if any(k in text for k in ("stock", "inventory")):
        return "low_stock", None

    return "help", None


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
            f"Showing {len(items)} active repair ticket(s). "
            "Open Admin → Operations Console to update status or add notes."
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
        answer=f"Showing latest {len(items)} CCTV inquiry(ies). Open Admin → Operations Console to issue quotations.",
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
    rows = [
        AssistantRow(
            title=entry.action,
            subtitle=entry.summary,
            badge=entry.entity_type,
        )
        for entry in items
    ]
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
        .where(Product.name.ilike(pattern) | Product.sku.ilike(pattern) | Product.compatibility.ilike(pattern))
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
                    subtitle=(
                        "Enter Name, unique SKU, INR price (stored as integer paise), "
                        "category, compatibility, and initial stock."
                    ),
                ),
                AssistantRow(
                    title="3. Save as Draft or Publish",
                    subtitle=(
                        "Leave 'Published' unchecked while drafting; check 'Published' for /shop "
                        "and 'Featured' for Home."
                    ),
                ),
                AssistantRow(
                    title="4. Upload photos",
                    subtitle="After saving, click Upload Image to attach JPEG, PNG, or WebP photos (max 5 MB each).",
                ),
                AssistantRow(
                    title="5. Verify storefront",
                    subtitle="Open /shop to confirm price, photo, and stock badge display correctly.",
                ),
            ],
            suggestions=["Image upload rules", "How to adjust stock", "Show business summary"],
        )
    if intent == "guide_image_upload":
        return AssistantResponse(
            intent=intent,
            title="Product Image Upload Rules",
            answer="Images are validated server-side by actual file bytes (magic bytes), not just filename extension.",
            rows=[
                AssistantRow(title="Allowed formats", subtitle="JPEG (.jpg), PNG (.png), and WebP (.webp) only."),
                AssistantRow(
                    title="Blocked formats",
                    subtitle="SVG, HTML, scripts, and executables are automatically rejected.",
                ),
                AssistantRow(title="Max file size", subtitle="5 MB per image."),
                AssistantRow(
                    title="Storage & safety",
                    subtitle="Saved with generated UUID filenames and served with X-Content-Type-Options: nosniff.",
                ),
            ],
            suggestions=["How to upload a product", "Show business summary"],
        )
    if intent == "guide_stock":
        return AssistantResponse(
            intent=intent,
            title="How to Adjust Inventory Safely",
            answer="Every stock change is row-locked atomically and written to inventory_movements and audit_logs.",
            rows=[
                AssistantRow(
                    title="1. Open Admin → Products & Images",
                    subtitle="Find the product row and click Stock.",
                ),
                AssistantRow(
                    title="2. Enter delta quantity",
                    subtitle="Use a positive number to restock (e.g., 10) or negative to deduct (e.g., -2).",
                ),
                AssistantRow(
                    title="3. Provide a reason (mandatory)",
                    subtitle="Examples: 'Supplier restock', 'Damaged unit', 'Physical count correction'.",
                ),
                AssistantRow(
                    title="Anti-overselling protection",
                    subtitle="Adjustments pushing available stock below zero are blocked automatically.",
                ),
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
                AssistantRow(
                    title="Customer tracking",
                    subtitle="Uncheck 'Show note to customer' for private internal technician notes.",
                ),
                AssistantRow(
                    title="History & audit",
                    subtitle="Every status change writes to repair_status_history, audit_logs, and outbox_events.",
                ),
            ],
            suggestions=["Open repair tickets", "Show business summary"],
        )
    if intent == "guide_cctv":
        return AssistantResponse(
            intent=intent,
            title="CCTV & Quotation Guide",
            answer="A CCTV inquiry is not an order until the customer accepts the quotation with reference + phone.",
            rows=[
                AssistantRow(
                    title="1. Review inquiry",
                    subtitle="Open Admin → Operations Console → CCTV & Quotes.",
                ),
                AssistantRow(
                    title="2. Issue Quotation",
                    subtitle="Add line items (description, quantity, unit INR price); totals are computed server-side.",
                ),
                AssistantRow(
                    title="3. Customer acceptance",
                    subtitle="Customer enters HT-CCTV-... + phone on /track and checks confirm to accept.",
                ),
            ],
            suggestions=["CCTV inquiries", "Show business summary"],
        )
    if intent == "guide_security":
        return AssistantResponse(
            intent=intent,
            title="Admin Access & Security Rules",
            answer="Public customers never log in. Only pre-created ADMIN/STAFF accounts can access /admin.",
            rows=[
                AssistantRow(
                    title="Public signups OFF",
                    subtitle="Keep 'Allow new users to sign up', Google, and Phone disabled in Supabase.",
                ),
                AssistantRow(
                    title="Session expiry",
                    subtitle="Admin sessions auto-expire after 30 minutes of inactivity or JWT expiration.",
                ),
                AssistantRow(
                    title="Role separation",
                    subtitle=(
                        "STAFF manages repairs/CCTV/orders; only ADMIN manages products, images, "
                        "stock, roles, audit logs, and this assistant."
                    ),
                ),
            ],
            suggestions=["Recent audit log", "Show business summary"],
        )
    return AssistantResponse(
        intent="help",
        title="Built-in Internal Assistant",
        answer=(
            "I run 100% locally against the HI-Tech Solutions database with zero external APIs. "
            "I cannot answer unrelated questions or invent numbers — try one of the supported reports or guides below."
        ),
        suggestions=DEFAULT_SUGGESTIONS,
    )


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

    # Fallback partial substring match for SKUs, model numbers, or non-English terms.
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

    # Check admin-managed internal knowledge base (PostgreSQL FTS) before generic fallback.
    if intent == "help":
        docs = await search_knowledge_docs(session, message)
        if docs:
            return AssistantResponse(
                intent="knowledge_match",
                title="Matches from Internal Knowledge Base",
                answer=f"Found {len(docs)} published internal note(s)/SOP(s) matching your question:",
                rows=[
                    AssistantRow(
                        title=d.title,
                        subtitle=d.content[:280] + ("…" if len(d.content) > 280 else ""),
                        badge=d.category,
                    )
                    for d in docs
                ],
                suggestions=DEFAULT_SUGGESTIONS,
            )

    return _guide_response(intent)
