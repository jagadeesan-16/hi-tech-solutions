"""Business logic for catalog, categories, products, images, and inventory movements."""

import re
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, ErrorCode, NotFoundError
from app.modules.auth.service import record_audit_log
from app.modules.catalog.models import Category, InventoryMovement, Product, ProductImage
from app.modules.catalog.schemas import (
    AvailabilityStatus,
    BulkImportRowResult,
    BulkProductRow,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    ProductCreateRequest,
    ProductDuplicateRequest,
    ProductGroup,
    ProductSort,
    ProductUpdateRequest,
)
from app.modules.catalog.uploads import (
    SUPABASE_PATH_PREFIX,
    delete_product_image,
    detect_allowed_image_type,
    load_product_image_bytes,
    optimize_image_bytes,
    resolve_image_file,
    save_product_image,
)

_SLUG_CLEAN = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    cleaned = _SLUG_CLEAN.sub("-", text.strip().lower()).strip("-")
    if not cleaned:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Could not derive a valid URL slug.", status_code=422)
    return cleaned[:180]


def compute_availability(product: Product) -> AvailabilityStatus:
    if not product.track_inventory:
        return "check_availability"
    available = max(0, product.stock_quantity - product.reserved_quantity)
    if available == 0:
        return "out_of_stock"
    if available <= 3:
        return "low_stock"
    return "in_stock"


# --- Categories ---


async def list_categories(session: AsyncSession, *, active_only: bool = True) -> list[Category]:
    stmt = select(Category)
    if active_only:
        stmt = stmt.where(Category.is_active.is_(True))
    stmt = stmt.order_by(Category.sort_order.asc(), Category.name.asc())
    return list((await session.execute(stmt)).scalars().all())


async def create_category(
    session: AsyncSession,
    *,
    payload: CategoryCreateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> Category:
    slug = payload.slug or slugify(payload.name)
    exists = (await session.execute(select(Category.id).where(Category.slug == slug))).scalar_one_or_none()
    if exists is not None:
        raise ConflictError(f"Category slug '{slug}' already exists.")

    category = Category(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description.strip() if payload.description else None,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    session.add(category)
    await session.flush()
    record_audit_log(
        session,
        actor_id=actor_id,
        action="category.created",
        entity_type="category",
        entity_id=str(category.id),
        summary=f"Created category '{category.name}'",
        metadata={"slug": category.slug},
        request_id=request_id,
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError(f"Category slug '{slug}' already exists.") from None
    await session.refresh(category)
    return category


async def update_category(
    session: AsyncSession,
    *,
    category_id: UUID,
    payload: CategoryUpdateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> Category:
    category = (await session.execute(select(Category).where(Category.id == category_id))).scalar_one_or_none()
    if category is None:
        raise NotFoundError("Category not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "slug" in updates and updates["slug"] != category.slug:
        taken = (
            await session.execute(select(Category.id).where(Category.slug == updates["slug"]))
        ).scalar_one_or_none()
        if taken is not None:
            raise ConflictError(f"Category slug '{updates['slug']}' already exists.")

    for field, value in updates.items():
        setattr(category, field, value.strip() if isinstance(value, str) else value)

    record_audit_log(
        session,
        actor_id=actor_id,
        action="category.updated",
        entity_type="category",
        entity_id=str(category.id),
        summary=f"Updated category '{category.name}'",
        metadata={"fields": sorted(updates.keys())},
        request_id=request_id,
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError(f"Category slug '{category.slug}' already exists.") from None
    await session.refresh(category)
    return category


# --- Products ---


def _apply_sort(stmt: Select[Product], sort: ProductSort) -> Select[Product]:
    if sort == "price_asc":
        return stmt.order_by(Product.price_paise.asc(), Product.created_at.desc())
    if sort == "price_desc":
        return stmt.order_by(Product.price_paise.desc(), Product.created_at.desc())
    if sort == "name_asc":
        return stmt.order_by(Product.name.asc())
    return stmt.order_by(Product.created_at.desc())


PRODUCT_GROUP_KEYWORDS: dict[str, tuple[str, ...]] = {
    "accessories": (
        "case",
        "cover",
        "pouch",
        "flip",
        "cable",
        "usb",
        "charger",
        "adapter",
        "holder",
        "stand",
        "mount",
        "otg",
        "power bank",
        "powerbank",
        "power adapter",
        "type-c",
        "type c",
        "lightning",
        "supervooc",
        "fast charge",
        "turbo",
        "cord",
    ),
    "audio-glass": (
        "audio",
        "earphone",
        "earbud",
        "headphone",
        "headset",
        "neckband",
        "neck band",
        "boat",
        "rockers",
        "airdopes",
        "tws",
        "buds",
        "speaker",
        "soundbar",
        "bluetooth",
        "wired",
        "aux",
        "glass",
        "screen",
        "screenguard",
        "protector",
        "tempered",
        "hydrogel",
        "membrane",
        "camera lens",
    ),
    "refurbished": (
        "refurb",
        "second",
        "2nd",
        "used",
        "pre-owned",
        "preowned",
        "old phone",
        "laptop",
        "desktop",
        "computer",
        "macbook",
        "chromebook",
        "notebook",
        "open box",
    ),
}


async def list_products(
    session: AsyncSession,
    *,
    public_only: bool,
    search: str | None = None,
    category_slug: str | None = None,
    group: ProductGroup | None = None,
    featured_only: bool = False,
    min_price_paise: int | None = None,
    max_price_paise: int | None = None,
    sort: ProductSort = "newest",
    limit: int = 24,
    offset: int = 0,
) -> tuple[list[Product], int]:
    filters: list[ColumnElement[bool]] = []
    if public_only:
        filters.append(Product.is_published.is_(True))
        filters.append(Product.is_archived.is_(False))
    if featured_only:
        filters.append(Product.is_featured.is_(True))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(Product.name.ilike(pattern) | Product.sku.ilike(pattern) | Product.compatibility.ilike(pattern))
    if min_price_paise is not None:
        filters.append(Product.price_paise >= min_price_paise)
    if max_price_paise is not None:
        filters.append(Product.price_paise <= max_price_paise)

    count_stmt = select(func.count()).select_from(Product)
    data_stmt = select(Product).options(selectinload(Product.category), selectinload(Product.images))

    joined_category = False
    if category_slug:
        count_stmt = count_stmt.join(Category, Category.id == Product.category_id)
        data_stmt = data_stmt.join(Category, Category.id == Product.category_id)
        joined_category = True
        filters.append(Category.slug == category_slug)
        if public_only:
            filters.append(Category.is_active.is_(True))

    if group and group in PRODUCT_GROUP_KEYWORDS:
        if not joined_category:
            count_stmt = count_stmt.outerjoin(Category, Category.id == Product.category_id)
            data_stmt = data_stmt.outerjoin(Category, Category.id == Product.category_id)
        clauses: list[ColumnElement[bool]] = []
        for kw in PRODUCT_GROUP_KEYWORDS[group]:
            pat = f"%{kw}%"
            clauses.append(Product.name.ilike(pat))
            clauses.append(Category.name.ilike(pat))
            clauses.append(Category.slug.ilike(pat))
        filters.append(or_(*clauses))

    if filters:
        count_stmt = count_stmt.where(*filters)
        data_stmt = data_stmt.where(*filters)

    total = int((await session.execute(count_stmt)).scalar_one())
    data_stmt = _apply_sort(data_stmt, sort).limit(limit).offset(offset)
    items = list((await session.execute(data_stmt)).scalars().all())
    return items, total


async def get_public_product_by_slug(session: AsyncSession, slug: str) -> Product:
    stmt = (
        select(Product)
        .options(selectinload(Product.category), selectinload(Product.images))
        .where(
            Product.slug == slug,
            Product.is_published.is_(True),
            Product.is_archived.is_(False),
        )
    )
    product = (await session.execute(stmt)).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found.")
    return product


async def get_product_by_id(session: AsyncSession, product_id: UUID, *, public_only: bool = False) -> Product:
    stmt = (
        select(Product)
        .options(selectinload(Product.category), selectinload(Product.images))
        .where(Product.id == product_id)
    )
    if public_only:
        stmt = stmt.where(Product.is_published.is_(True), Product.is_archived.is_(False))
    product = (await session.execute(stmt)).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found.")
    return product


async def create_product(
    session: AsyncSession,
    *,
    payload: ProductCreateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> Product:
    slug = payload.slug or slugify(payload.name)
    sku = payload.sku.strip().upper()

    slug_exists = (await session.execute(select(Product.id).where(Product.slug == slug))).scalar_one_or_none()
    if slug_exists is not None:
        raise ConflictError(f"Product slug '{slug}' already exists.")
    sku_exists = (await session.execute(select(Product.id).where(Product.sku == sku))).scalar_one_or_none()
    if sku_exists is not None:
        raise ConflictError(f"SKU '{sku}' already exists.")

    if payload.category_id is not None:
        cat_exists = (
            await session.execute(select(Category.id).where(Category.id == payload.category_id))
        ).scalar_one_or_none()
        if cat_exists is None:
            raise NotFoundError("Selected category not found.")

    product = Product(
        name=payload.name.strip(),
        slug=slug,
        sku=sku,
        category_id=payload.category_id,
        description=payload.description.strip() if payload.description else None,
        compatibility=payload.compatibility.strip() if payload.compatibility else None,
        price_paise=payload.price_paise,
        stock_quantity=payload.stock_quantity,
        reserved_quantity=0,
        track_inventory=payload.track_inventory,
        is_published=payload.is_published,
        is_featured=payload.is_featured,
        is_archived=False,
    )
    session.add(product)
    await session.flush()

    if payload.stock_quantity > 0:
        session.add(
            InventoryMovement(
                product_id=product.id,
                delta_quantity=payload.stock_quantity,
                quantity_after=payload.stock_quantity,
                reason="Initial stock on product creation",
                actor_id=actor_id,
            )
        )

    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.created",
        entity_type="product",
        entity_id=str(product.id),
        summary=f"Created product '{product.name}' ({product.sku})",
        metadata={"sku": product.sku, "price_paise": product.price_paise, "stock": product.stock_quantity},
        request_id=request_id,
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError("Product SKU or slug conflicted with a concurrent update.") from None
    return await get_product_by_id(session, product.id)


async def update_product(
    session: AsyncSession,
    *,
    product_id: UUID,
    payload: ProductUpdateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> Product:
    product = await get_product_by_id(session, product_id)
    updates = payload.model_dump(exclude_unset=True)

    if "slug" in updates and updates["slug"] != product.slug:
        taken = (await session.execute(select(Product.id).where(Product.slug == updates["slug"]))).scalar_one_or_none()
        if taken is not None:
            raise ConflictError(f"Product slug '{updates['slug']}' already exists.")
    if "sku" in updates and updates["sku"] is not None:
        normalized_sku = updates["sku"].strip().upper()
        if normalized_sku != product.sku:
            taken = (
                await session.execute(select(Product.id).where(Product.sku == normalized_sku))
            ).scalar_one_or_none()
            if taken is not None:
                raise ConflictError(f"SKU '{normalized_sku}' already exists.")
        updates["sku"] = normalized_sku
    if updates.get("category_id") is not None:
        cat_exists = (
            await session.execute(select(Category.id).where(Category.id == updates["category_id"]))
        ).scalar_one_or_none()
        if cat_exists is None:
            raise NotFoundError("Selected category not found.")

    for field, value in updates.items():
        setattr(product, field, value.strip() if isinstance(value, str) else value)

    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.updated",
        entity_type="product",
        entity_id=str(product.id),
        summary=f"Updated product '{product.name}' ({product.sku})",
        metadata={"fields": sorted(updates.keys())},
        request_id=request_id,
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError("Product SKU or slug conflicted with a concurrent update.") from None
    return await get_product_by_id(session, product.id)


async def archive_product(
    session: AsyncSession,
    *,
    product_id: UUID,
    actor_id: UUID,
    request_id: str | None = None,
) -> Product:
    product = await get_product_by_id(session, product_id)
    product.is_archived = True
    product.is_published = False
    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.archived",
        entity_type="product",
        entity_id=str(product.id),
        summary=f"Archived product '{product.name}' ({product.sku})",
        request_id=request_id,
    )
    await session.commit()
    return await get_product_by_id(session, product.id)


# --- Inventory adjustments (row-locked, atomic) ---


async def adjust_inventory(
    session: AsyncSession,
    *,
    product_id: UUID,
    delta_quantity: int,
    reason: str,
    actor_id: UUID,
    request_id: str | None = None,
) -> InventoryMovement:
    if delta_quantity == 0:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Adjustment quantity must not be zero.", status_code=422)

    stmt = select(Product).where(Product.id == product_id).with_for_update()
    product = (await session.execute(stmt)).scalar_one_or_none()
    if product is None:
        raise NotFoundError("Product not found.")

    new_qty = product.stock_quantity + delta_quantity
    if new_qty < 0 or new_qty < product.reserved_quantity:
        raise ConflictError("Stock adjustment would result in negative available inventory.")

    product.stock_quantity = new_qty
    movement = InventoryMovement(
        product_id=product.id,
        delta_quantity=delta_quantity,
        quantity_after=new_qty,
        reason=reason.strip(),
        actor_id=actor_id,
    )
    session.add(movement)
    record_audit_log(
        session,
        actor_id=actor_id,
        action="inventory.adjusted",
        entity_type="product",
        entity_id=str(product.id),
        summary=f"Adjusted stock for {product.sku} by {delta_quantity:+d} (now {new_qty})",
        metadata={"delta": delta_quantity, "after": new_qty, "reason": reason.strip()},
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(movement)
    return movement


# --- Images ---


async def add_product_image(
    session: AsyncSession,
    *,
    settings: Settings,
    product_id: UUID,
    data: bytes,
    alt_text: str | None,
    actor_id: UUID,
    request_id: str | None = None,
) -> ProductImage:
    product = await get_product_by_id(session, product_id)
    mime_type, ext = detect_allowed_image_type(data)
    data, mime_type, ext = optimize_image_bytes(data, mime_type=mime_type, ext=ext)
    storage_path = await save_product_image(settings, product.id, data, mime_type=mime_type, ext=ext)

    has_existing = bool(product.images)
    image = ProductImage(
        product_id=product.id,
        storage_path=storage_path,
        mime_type=mime_type,
        size_bytes=len(data),
        alt_text=alt_text.strip()[:200] if alt_text else product.name[:200],
        is_primary=not has_existing,
        sort_order=len(product.images),
    )
    session.add(image)
    await session.flush()

    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.image_uploaded",
        entity_type="product_image",
        entity_id=str(image.id),
        summary=f"Uploaded image for {product.sku} ({mime_type}, {len(data)} bytes)",
        metadata={"product_id": str(product.id), "mime_type": mime_type, "size_bytes": len(data)},
        request_id=request_id,
    )
    await session.commit()
    await session.refresh(image)
    return image


async def remove_product_image(
    session: AsyncSession,
    *,
    settings: Settings,
    product_id: UUID,
    image_id: UUID,
    actor_id: UUID,
    request_id: str | None = None,
) -> None:
    stmt = select(ProductImage).where(ProductImage.id == image_id, ProductImage.product_id == product_id)
    image = (await session.execute(stmt)).scalar_one_or_none()
    if image is None:
        raise NotFoundError("Product image not found.")

    storage_path = image.storage_path
    await session.delete(image)
    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.image_deleted",
        entity_type="product_image",
        entity_id=str(image_id),
        summary=f"Deleted image from product {product_id}",
        metadata={"product_id": str(product_id)},
        request_id=request_id,
    )
    await session.commit()
    await delete_product_image(settings, storage_path)


async def get_image_record(session: AsyncSession, image_id: UUID) -> ProductImage:
    image = (await session.execute(select(ProductImage).where(ProductImage.id == image_id))).scalar_one_or_none()
    if image is None:
        raise NotFoundError("Image not found.")
    return image


def _generate_sku_from_name(name: str, existing_skus: set[str]) -> str:
    tokens = [tok for tok in re.sub(r"[^A-Za-z0-9]+", " ", name.upper()).split() if tok]
    base = "-".join(tokens[:3])[:20] or "ITEM"
    candidate = base
    counter = 2
    while candidate in existing_skus:
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


async def _ensure_unique_slug(session: AsyncSession, base_name: str, used_slugs: set[str]) -> str:
    try:
        base = slugify(base_name)
    except AppError:
        base = "product"
    candidate = base
    counter = 2
    while candidate in used_slugs:
        candidate = f"{base[:170]}-{counter}"
        counter += 1
    used_slugs.add(candidate)
    return candidate


async def bulk_import_products(
    session: AsyncSession,
    *,
    items: list[BulkProductRow],
    actor_id: UUID,
    request_id: str | None = None,
) -> tuple[int, int, int, list[BulkImportRowResult]]:
    existing_skus = set((await session.execute(select(Product.sku))).scalars().all())
    used_slugs = set((await session.execute(select(Product.slug))).scalars().all())
    categories_by_slug: dict[str, Category] = {
        cat.slug: cat for cat in (await session.execute(select(Category))).scalars().all()
    }

    created = 0
    skipped = 0
    errors = 0
    results: list[BulkImportRowResult] = []

    for idx, row in enumerate(items, start=1):
        name = row.name.strip()
        if len(name) < 2:
            errors += 1
            results.append(
                BulkImportRowResult(
                    row_number=idx, name=row.name, sku=row.sku, status="error", message="Name is too short."
                )
            )
            continue

        raw_sku = row.sku.strip().upper() if row.sku and row.sku.strip() else None
        if raw_sku and raw_sku in existing_skus:
            skipped += 1
            results.append(
                BulkImportRowResult(
                    row_number=idx,
                    name=name,
                    sku=raw_sku,
                    status="skipped_duplicate",
                    message=f"SKU '{raw_sku}' already exists.",
                )
            )
            continue

        sku = raw_sku or _generate_sku_from_name(name, existing_skus)
        existing_skus.add(sku)
        slug = await _ensure_unique_slug(session, name, used_slugs)

        category_id: UUID | None = None
        if row.category_name and row.category_name.strip():
            cat_name = row.category_name.strip()[:100]
            try:
                cat_slug = slugify(cat_name)[:120]
            except AppError:
                cat_slug = ""
            if cat_slug:
                existing_cat = categories_by_slug.get(cat_slug)
                if existing_cat is None:
                    existing_cat = Category(name=cat_name, slug=cat_slug, is_active=True)
                    session.add(existing_cat)
                    await session.flush()
                    categories_by_slug[cat_slug] = existing_cat
                category_id = existing_cat.id

        product = Product(
            name=name,
            slug=slug,
            sku=sku,
            category_id=category_id,
            description=row.description.strip() if row.description and row.description.strip() else None,
            compatibility=row.compatibility.strip() if row.compatibility and row.compatibility.strip() else None,
            price_paise=row.price_paise,
            stock_quantity=row.stock_quantity,
            track_inventory=True,
            is_published=row.is_published,
            is_featured=False,
        )
        session.add(product)
        await session.flush()

        if row.stock_quantity > 0:
            session.add(
                InventoryMovement(
                    product_id=product.id,
                    delta_quantity=row.stock_quantity,
                    quantity_after=row.stock_quantity,
                    reason="Bulk CSV import initial stock",
                    actor_id=actor_id,
                )
            )

        created += 1
        results.append(
            BulkImportRowResult(row_number=idx, name=name, sku=sku, status="created", message="Imported successfully.")
        )

    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.bulk_imported",
        entity_type="product",
        entity_id="bulk",
        summary=f"Bulk imported {created} product(s) ({skipped} duplicate, {errors} error)",
        metadata={"created": created, "skipped": skipped, "errors": errors},
        request_id=request_id,
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError("Bulk import conflicted with a concurrent catalog change. Please retry.") from None
    return created, skipped, errors, results


async def duplicate_product(
    session: AsyncSession,
    *,
    settings: Settings,
    source_id: UUID,
    payload: ProductDuplicateRequest,
    actor_id: UUID,
    request_id: str | None = None,
) -> Product:
    source = await get_product_by_id(session, source_id)
    existing_skus = set((await session.execute(select(Product.sku))).scalars().all())
    used_slugs = set((await session.execute(select(Product.slug))).scalars().all())

    new_name = payload.name.strip()
    raw_sku = payload.sku.strip().upper() if payload.sku and payload.sku.strip() else None
    if raw_sku and raw_sku in existing_skus:
        raise ConflictError(f"SKU '{raw_sku}' already exists.")
    new_sku = raw_sku or _generate_sku_from_name(new_name, existing_skus)
    new_slug = await _ensure_unique_slug(session, new_name, used_slugs)

    clone = Product(
        name=new_name,
        slug=new_slug,
        sku=new_sku,
        category_id=source.category_id,
        description=source.description,
        compatibility=source.compatibility,
        price_paise=payload.price_paise if payload.price_paise is not None else source.price_paise,
        stock_quantity=payload.stock_quantity,
        track_inventory=source.track_inventory,
        is_published=payload.is_published,
        is_featured=False,
    )
    session.add(clone)
    await session.flush()

    if payload.stock_quantity > 0:
        session.add(
            InventoryMovement(
                product_id=clone.id,
                delta_quantity=payload.stock_quantity,
                quantity_after=payload.stock_quantity,
                reason=f"Initial stock (duplicated from {source.sku})",
                actor_id=actor_id,
            )
        )

    if payload.copy_image and source.images:
        src_img = source.images[0]
        raw_bytes: bytes | None = None
        if src_img.storage_path.startswith(SUPABASE_PATH_PREFIX):
            raw_bytes = await load_product_image_bytes(settings, src_img.storage_path)
        else:
            local_file = resolve_image_file(src_img.storage_path)
            if local_file is not None:
                raw_bytes = local_file.read_bytes()
        if raw_bytes:
            mime_type, ext = detect_allowed_image_type(raw_bytes)
            raw_bytes, mime_type, ext = optimize_image_bytes(raw_bytes, mime_type=mime_type, ext=ext)
            new_path = await save_product_image(settings, clone.id, raw_bytes, mime_type=mime_type, ext=ext)
            session.add(
                ProductImage(
                    product_id=clone.id,
                    storage_path=new_path,
                    mime_type=mime_type,
                    size_bytes=len(raw_bytes),
                    alt_text=new_name[:200],
                    is_primary=True,
                    sort_order=0,
                )
            )

    record_audit_log(
        session,
        actor_id=actor_id,
        action="product.duplicated",
        entity_type="product",
        entity_id=str(clone.id),
        summary=f"Duplicated '{source.sku}' into '{clone.name}' ({clone.sku})",
        metadata={"source_id": str(source.id), "copy_image": payload.copy_image},
        request_id=request_id,
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise ConflictError(
            "Duplicate product SKU or slug conflicted with a concurrent update. Please retry."
        ) from None
    return await get_product_by_id(session, clone.id)


async def optimize_existing_images(
    session: AsyncSession,
    *,
    settings: Settings,
    batch_size: int,
    min_bytes: int,
    actor_id: UUID,
    request_id: str | None = None,
) -> tuple[int, int, int, int]:
    """Compress a small batch of oversized product images to WebP safely without downtime.

    Returns (optimized_count, skipped_count, remaining_count, saved_bytes).
    """
    stmt = (
        select(ProductImage)
        .where(ProductImage.size_bytes >= min_bytes)
        .order_by(ProductImage.size_bytes.desc())
        .limit(batch_size)
    )
    images = list((await session.execute(stmt)).scalars().all())
    optimized_count = 0
    skipped_count = 0
    saved_bytes = 0
    processed_ids: list[UUID] = []

    for img in images:
        processed_ids.append(img.id)
        if img.storage_path.startswith(SUPABASE_PATH_PREFIX):
            raw_bytes = await load_product_image_bytes(settings, img.storage_path, use_cache=False)
        else:
            local_file = resolve_image_file(img.storage_path)
            raw_bytes = local_file.read_bytes() if local_file is not None else None

        if raw_bytes is None:
            skipped_count += 1
            continue

        ext = "webp" if img.mime_type == "image/webp" else ("png" if img.mime_type == "image/png" else "jpg")
        new_data, new_mime, new_ext = optimize_image_bytes(raw_bytes, mime_type=img.mime_type, ext=ext)
        old_size = len(raw_bytes)
        new_size = len(new_data)
        del raw_bytes
        if new_size >= old_size:
            del new_data
            skipped_count += 1
            continue

        old_path = img.storage_path
        new_path = await save_product_image(settings, img.product_id, new_data, mime_type=new_mime, ext=new_ext)
        del new_data
        delta = old_size - new_size
        img.storage_path = new_path
        img.mime_type = new_mime
        img.size_bytes = new_size
        await session.commit()
        await delete_product_image(settings, old_path)

        optimized_count += 1
        saved_bytes += delta

    remaining_stmt = select(func.count()).select_from(ProductImage).where(ProductImage.size_bytes >= min_bytes)
    if skipped_count > 0 and processed_ids:
        remaining_stmt = remaining_stmt.where(ProductImage.id.notin_(processed_ids))
    remaining_count = int((await session.execute(remaining_stmt)).scalar_one())

    if optimized_count > 0:
        record_audit_log(
            session,
            actor_id=actor_id,
            action="product.images_optimized",
            entity_type="product_image",
            entity_id=None,
            summary=f"Optimized {optimized_count} oversized product image(s), saved {saved_bytes / 1048576:.1f} MB",
            metadata={"optimized_count": optimized_count, "skipped_count": skipped_count, "saved_bytes": saved_bytes},
            request_id=request_id,
        )
        await session.commit()

    return optimized_count, skipped_count, remaining_count, saved_bytes
