"""Business logic for catalog, categories, products, images, and inventory movements."""

import re
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.errors import AppError, ConflictError, ErrorCode, NotFoundError
from app.modules.auth.service import record_audit_log
from app.modules.catalog.models import Category, InventoryMovement, Product, ProductImage
from app.modules.catalog.schemas import (
    AvailabilityStatus,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    ProductCreateRequest,
    ProductSort,
    ProductUpdateRequest,
)
from app.modules.catalog.uploads import (
    delete_product_image,
    detect_allowed_image_type,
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
    await session.commit()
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
    await session.commit()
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


async def list_products(
    session: AsyncSession,
    *,
    public_only: bool,
    search: str | None = None,
    category_slug: str | None = None,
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

    if category_slug:
        count_stmt = count_stmt.join(Category, Category.id == Product.category_id)
        data_stmt = data_stmt.join(Category, Category.id == Product.category_id)
        filters.append(Category.slug == category_slug)
        if public_only:
            filters.append(Category.is_active.is_(True))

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
    await session.commit()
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
    await session.commit()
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
