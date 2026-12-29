"""Validated request/response DTOs for catalog, products, images, and inventory."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AvailabilityStatus = Literal["in_stock", "low_stock", "out_of_stock", "check_availability"]
ProductSort = Literal["newest", "price_asc", "price_desc", "name_asc"]
ProductGroup = Literal["accessories", "audio-glass", "refurbished"]


class CategoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=100)
    slug: str | None = Field(default=None, min_length=2, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=1000)
    sort_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True


class CategoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=100)
    slug: str | None = Field(default=None, min_length=2, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=1000)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_active: bool | None = None


class CategoryResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    sort_order: int
    is_active: bool


class ProductImageResponse(BaseModel):
    id: UUID
    url: str
    mime_type: str
    size_bytes: int
    alt_text: str | None
    is_primary: bool
    sort_order: int


class ProductCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=180)
    slug: str | None = Field(default=None, min_length=2, max_length=200, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    sku: str = Field(min_length=2, max_length=80)
    category_id: UUID | None = None
    description: str | None = Field(default=None, max_length=4000)
    compatibility: str | None = Field(default=None, max_length=240)
    price_paise: int = Field(ge=0, le=100_000_000)
    stock_quantity: int = Field(default=0, ge=0, le=1_000_000)
    track_inventory: bool = True
    is_published: bool = False
    is_featured: bool = False


class ProductUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=180)
    slug: str | None = Field(default=None, min_length=2, max_length=200, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    sku: str | None = Field(default=None, min_length=2, max_length=80)
    category_id: UUID | None = None
    description: str | None = Field(default=None, max_length=4000)
    compatibility: str | None = Field(default=None, max_length=240)
    price_paise: int | None = Field(default=None, ge=0, le=100_000_000)
    track_inventory: bool | None = None
    is_published: bool | None = None
    is_featured: bool | None = None
    is_archived: bool | None = None


class PublicProductResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    sku: str
    category: CategoryResponse | None
    description: str | None
    compatibility: str | None
    price_paise: int
    track_inventory: bool
    availability: AvailabilityStatus
    is_featured: bool
    images: list[ProductImageResponse]


class AdminProductResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    sku: str
    category: CategoryResponse | None
    description: str | None
    compatibility: str | None
    price_paise: int
    stock_quantity: int
    reserved_quantity: int
    available_quantity: int
    track_inventory: bool
    availability: AvailabilityStatus
    is_published: bool
    is_featured: bool
    is_archived: bool
    images: list[ProductImageResponse]
    created_at: datetime
    updated_at: datetime


class PaginatedPublicProductsResponse(BaseModel):
    items: list[PublicProductResponse]
    total: int
    limit: int
    offset: int


class PaginatedAdminProductsResponse(BaseModel):
    items: list[AdminProductResponse]
    total: int
    limit: int
    offset: int


class ProductAvailabilityResponse(BaseModel):
    product_id: UUID
    track_inventory: bool
    availability: AvailabilityStatus


class InventoryAdjustmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    delta_quantity: int = Field(ge=-100_000, le=100_000)
    reason: str = Field(min_length=3, max_length=300)


class InventoryMovementResponse(BaseModel):
    id: UUID
    product_id: UUID
    delta_quantity: int
    quantity_after: int
    reason: str
    actor_id: UUID | None
    created_at: datetime


class BulkProductRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=180)
    category_name: str | None = Field(default=None, max_length=100)
    sku: str | None = Field(default=None, max_length=80)
    price_paise: int = Field(ge=0, le=100_000_000)
    stock_quantity: int = Field(default=0, ge=0, le=1_000_000)
    compatibility: str | None = Field(default=None, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    is_published: bool = False


class BulkImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[BulkProductRow] = Field(min_length=1, max_length=250)


class BulkImportRowResult(BaseModel):
    row_number: int
    name: str
    sku: str | None
    status: Literal["created", "skipped_duplicate", "error"]
    message: str


class BulkImportResponse(BaseModel):
    created_count: int
    skipped_count: int
    error_count: int
    results: list[BulkImportRowResult]


class ProductDuplicateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=180)
    sku: str | None = Field(default=None, max_length=80)
    price_paise: int | None = Field(default=None, ge=0, le=100_000_000)
    stock_quantity: int = Field(default=0, ge=0, le=1_000_000)
    copy_image: bool = True
    is_published: bool = False


class OptimizeImagesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_size: int = Field(default=8, ge=1, le=20)
    min_bytes: int = Field(default=250_000, ge=50_000, le=5_000_000)


class OptimizeImagesResponse(BaseModel):
    optimized_count: int
    skipped_count: int
    remaining_count: int
    saved_bytes: int
