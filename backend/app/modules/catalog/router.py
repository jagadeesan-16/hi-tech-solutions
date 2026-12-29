"""Public catalog endpoints and ADMIN-only CRUD, inventory adjustment, and image upload."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.core.logging import request_id_ctx
from app.modules.auth.deps import get_db_session, require_admin
from app.modules.auth.service import AuthorizedUser
from app.modules.catalog.models import Category, Product, ProductImage
from app.modules.catalog.schemas import (
    AdminProductResponse,
    BulkImportRequest,
    BulkImportResponse,
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
    InventoryAdjustmentRequest,
    InventoryMovementResponse,
    OptimizeImagesRequest,
    OptimizeImagesResponse,
    PaginatedAdminProductsResponse,
    PaginatedPublicProductsResponse,
    ProductAvailabilityResponse,
    ProductCreateRequest,
    ProductDuplicateRequest,
    ProductGroup,
    ProductImageResponse,
    ProductSort,
    ProductUpdateRequest,
    PublicProductResponse,
)
from app.modules.catalog.service import (
    add_product_image,
    adjust_inventory,
    archive_product,
    bulk_import_products,
    compute_availability,
    create_category,
    create_product,
    duplicate_product,
    get_image_record,
    get_product_by_id,
    get_public_product_by_slug,
    list_categories,
    list_products,
    optimize_existing_images,
    remove_product_image,
    update_category,
    update_product,
)
from app.modules.catalog.uploads import (
    MAX_IMAGE_BYTES,
    SUPABASE_PATH_PREFIX,
    load_product_image_bytes,
    resolve_image_file,
)

catalog_router = APIRouter(tags=["catalog"])
admin_catalog_router = APIRouter(prefix="/admin", tags=["admin-catalog"])


def _to_category(cat: Category) -> CategoryResponse:
    return CategoryResponse(
        id=cat.id,
        name=cat.name,
        slug=cat.slug,
        description=cat.description,
        sort_order=cat.sort_order,
        is_active=cat.is_active,
    )


def _to_image(img: ProductImage) -> ProductImageResponse:
    return ProductImageResponse(
        id=img.id,
        url=f"/api/v1/catalog/images/{img.id}?v={img.size_bytes}",
        mime_type=img.mime_type,
        size_bytes=img.size_bytes,
        alt_text=img.alt_text,
        is_primary=img.is_primary,
        sort_order=img.sort_order,
    )


def _to_public_product(product: Product) -> PublicProductResponse:
    return PublicProductResponse(
        id=product.id,
        name=product.name,
        slug=product.slug,
        sku=product.sku,
        category=_to_category(product.category) if product.category else None,
        description=product.description,
        compatibility=product.compatibility,
        price_paise=product.price_paise,
        track_inventory=product.track_inventory,
        availability=compute_availability(product),
        is_featured=product.is_featured,
        images=[_to_image(img) for img in product.images],
    )


def _to_admin_product(product: Product) -> AdminProductResponse:
    return AdminProductResponse(
        id=product.id,
        name=product.name,
        slug=product.slug,
        sku=product.sku,
        category=_to_category(product.category) if product.category else None,
        description=product.description,
        compatibility=product.compatibility,
        price_paise=product.price_paise,
        stock_quantity=product.stock_quantity,
        reserved_quantity=product.reserved_quantity,
        available_quantity=max(0, product.stock_quantity - product.reserved_quantity),
        track_inventory=product.track_inventory,
        availability=compute_availability(product),
        is_published=product.is_published,
        is_featured=product.is_featured,
        is_archived=product.is_archived,
        images=[_to_image(img) for img in product.images],
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


# --- Public read-only routes ---


@catalog_router.get("/categories", response_model=list[CategoryResponse], summary="List public categories")
async def get_public_categories(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[CategoryResponse]:
    return [_to_category(c) for c in await list_categories(session, active_only=True)]


@catalog_router.get("/products", response_model=PaginatedPublicProductsResponse, summary="Browse published products")
async def get_public_products(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    category: Annotated[str | None, Query(max_length=120)] = None,
    group: ProductGroup | None = None,
    featured: bool = False,
    min_price_paise: Annotated[int | None, Query(ge=0)] = None,
    max_price_paise: Annotated[int | None, Query(ge=0)] = None,
    sort: ProductSort = "newest",
    limit: Annotated[int, Query(ge=1, le=60)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedPublicProductsResponse:
    items, total = await list_products(
        session,
        public_only=True,
        search=q,
        category_slug=category,
        group=group,
        featured_only=featured,
        min_price_paise=min_price_paise,
        max_price_paise=max_price_paise,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return PaginatedPublicProductsResponse(
        items=[_to_public_product(p) for p in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@catalog_router.get("/products/{slug}", response_model=PublicProductResponse, summary="Get published product by slug")
async def get_public_product(
    slug: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicProductResponse:
    return _to_public_product(await get_public_product_by_slug(session, slug))


@catalog_router.get(
    "/products/{product_id}/availability",
    response_model=ProductAvailabilityResponse,
    summary="Get product availability status",
)
async def get_product_availability(
    product_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProductAvailabilityResponse:
    product = await get_product_by_id(session, product_id, public_only=True)
    return ProductAvailabilityResponse(
        product_id=product.id,
        track_inventory=product.track_inventory,
        availability=compute_availability(product),
    )


@catalog_router.get("/catalog/images/{image_id}", summary="Serve validated product image")
async def serve_product_image(
    image_id: UUID,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    img = await get_image_record(session, image_id)
    etag = f'"{img.id}-{img.size_bytes}"'
    headers = {
        "Cache-Control": "public, max-age=31536000, immutable",
        "ETag": etag,
        "X-Content-Type-Options": "nosniff",
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)

    if img.storage_path.startswith(SUPABASE_PATH_PREFIX):
        settings: Settings = request.app.state.settings
        data = await load_product_image_bytes(settings, img.storage_path)
        if data is None:
            raise NotFoundError("Image file not found.")
        return Response(content=data, media_type=img.mime_type, headers=headers)

    file_path = resolve_image_file(img.storage_path)
    if file_path is None:
        raise NotFoundError("Image file not found.")
    return FileResponse(path=file_path, media_type=img.mime_type, headers=headers)


# --- Admin CRUD routes (ADMIN role only, audited) ---


@admin_catalog_router.get("/categories", response_model=list[CategoryResponse], summary="List all categories (admin)")
async def admin_list_categories(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[CategoryResponse]:
    return [_to_category(c) for c in await list_categories(session, active_only=False)]


@admin_catalog_router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create category (admin)",
)
async def admin_create_category(
    payload: CategoryCreateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CategoryResponse:
    cat = await create_category(session, payload=payload, actor_id=admin.user_id, request_id=request_id_ctx.get())
    return _to_category(cat)


@admin_catalog_router.patch(
    "/categories/{category_id}",
    response_model=CategoryResponse,
    summary="Update category (admin)",
)
async def admin_update_category(
    category_id: UUID,
    payload: CategoryUpdateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CategoryResponse:
    cat = await update_category(
        session,
        category_id=category_id,
        payload=payload,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_category(cat)


@admin_catalog_router.get(
    "/products",
    response_model=PaginatedAdminProductsResponse,
    summary="List all products including drafts and archived (admin)",
)
async def admin_list_products(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    category: Annotated[str | None, Query(max_length=120)] = None,
    sort: ProductSort = "newest",
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedAdminProductsResponse:
    items, total = await list_products(
        session,
        public_only=False,
        search=q,
        category_slug=category,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return PaginatedAdminProductsResponse(
        items=[_to_admin_product(p) for p in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@admin_catalog_router.post(
    "/products",
    response_model=AdminProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create product (admin)",
)
async def admin_create_product(
    payload: ProductCreateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminProductResponse:
    product = await create_product(session, payload=payload, actor_id=admin.user_id, request_id=request_id_ctx.get())
    return _to_admin_product(product)


@admin_catalog_router.post(
    "/products/bulk-import",
    response_model=BulkImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Bulk import up to 250 validated products (admin)",
)
async def admin_bulk_import_products(
    payload: BulkImportRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BulkImportResponse:
    created, skipped, errors, results = await bulk_import_products(
        session,
        items=payload.items,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return BulkImportResponse(
        created_count=created,
        skipped_count=skipped,
        error_count=errors,
        results=results,
    )


@admin_catalog_router.post(
    "/products/optimize-images",
    response_model=OptimizeImagesResponse,
    summary="Compress a batch of oversized product images to compact WebP (admin)",
)
async def admin_optimize_product_images(
    payload: OptimizeImagesRequest,
    request: Request,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> OptimizeImagesResponse:
    settings: Settings = request.app.state.settings
    optimized, skipped, remaining, saved = await optimize_existing_images(
        session,
        settings=settings,
        batch_size=payload.batch_size,
        min_bytes=payload.min_bytes,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return OptimizeImagesResponse(
        optimized_count=optimized,
        skipped_count=skipped,
        remaining_count=remaining,
        saved_bytes=saved,
    )


@admin_catalog_router.post(
    "/products/{product_id}/duplicate",
    response_model=AdminProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate an existing product with optional photo copy (admin)",
)
async def admin_duplicate_product(
    product_id: UUID,
    payload: ProductDuplicateRequest,
    request: Request,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminProductResponse:
    settings: Settings = request.app.state.settings
    clone = await duplicate_product(
        session,
        settings=settings,
        source_id=product_id,
        payload=payload,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_admin_product(clone)


@admin_catalog_router.patch(
    "/products/{product_id}",
    response_model=AdminProductResponse,
    summary="Update product (admin)",
)
async def admin_update_product(
    product_id: UUID,
    payload: ProductUpdateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminProductResponse:
    product = await update_product(
        session,
        product_id=product_id,
        payload=payload,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_admin_product(product)


@admin_catalog_router.delete(
    "/products/{product_id}",
    response_model=AdminProductResponse,
    summary="Archive product (admin; never hard-deletes history)",
)
async def admin_archive_product(
    product_id: UUID,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminProductResponse:
    product = await archive_product(
        session,
        product_id=product_id,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_admin_product(product)


@admin_catalog_router.post(
    "/inventory/adjustments",
    response_model=InventoryMovementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Atomically adjust product inventory with mandatory reason (admin)",
)
async def admin_adjust_inventory(
    payload: InventoryAdjustmentRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> InventoryMovementResponse:
    movement = await adjust_inventory(
        session,
        product_id=payload.product_id,
        delta_quantity=payload.delta_quantity,
        reason=payload.reason,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return InventoryMovementResponse(
        id=movement.id,
        product_id=movement.product_id,
        delta_quantity=movement.delta_quantity,
        quantity_after=movement.quantity_after,
        reason=movement.reason,
        actor_id=movement.actor_id,
        created_at=movement.created_at,
    )


@admin_catalog_router.post(
    "/products/{product_id}/images",
    response_model=ProductImageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload JPEG/PNG/WebP product image (max 5 MB, admin)",
)
async def admin_upload_product_image(
    product_id: UUID,
    request: Request,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    file: Annotated[UploadFile, File(...)],
    alt_text: Annotated[str | None, Form(max_length=200)] = None,
) -> ProductImageResponse:
    settings: Settings = request.app.state.settings
    data = await file.read(MAX_IMAGE_BYTES + 1)
    image = await add_product_image(
        session,
        settings=settings,
        product_id=product_id,
        data=data,
        alt_text=alt_text,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
    return _to_image(image)


@admin_catalog_router.delete(
    "/products/{product_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete product image (admin)",
)
async def admin_delete_product_image(
    product_id: UUID,
    image_id: UUID,
    request: Request,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    settings: Settings = request.app.state.settings
    await remove_product_image(
        session,
        settings=settings,
        product_id=product_id,
        image_id=image_id,
        actor_id=admin.user_id,
        request_id=request_id_ctx.get(),
    )
