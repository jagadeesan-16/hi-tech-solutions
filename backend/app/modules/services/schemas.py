"""Validated schemas for guest repairs, CCTV quotations, confirmed guest orders, and tracking."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

DeviceType = Literal["MOBILE", "LAPTOP", "DESKTOP_PC", "PC_BUILD", "EXCHANGE"]
PropertyType = Literal["HOME", "SHOP", "OFFICE", "WAREHOUSE", "OTHER"]

RepairStatus = Literal[
    "SUBMITTED",
    "REVIEWING",
    "ACCEPTED",
    "SCHEDULED",
    "IN_PROGRESS",
    "WAITING_FOR_PARTS",
    "READY_FOR_PICKUP",
    "COMPLETED",
    "CANCELLED",
]
CctvStatus = Literal[
    "INQUIRY",
    "REVIEWING",
    "SITE_VISIT",
    "QUOTED",
    "ACCEPTED",
    "DECLINED",
    "SCHEDULED",
    "COMPLETED",
    "CANCELLED",
]
OrderStatus = Literal[
    "PENDING",
    "CONFIRMED",
    "PROCESSING",
    "SHIPPED",
    "COMPLETED",
    "CANCELLED",
]
PaymentStatus = Literal["PENDING_VERIFICATION", "VERIFIED", "FAILED", "REFUNDED"]


# --- Guest Repair Requests ---


class RepairCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_type: DeviceType
    brand: str = Field(min_length=2, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    issue_description: str = Field(min_length=10, max_length=2000)
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=20)
    customer_email: EmailStr | None = None
    confirmed: Literal[True]


class RepairStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: RepairStatus
    note: str | None = Field(default=None, max_length=1000)
    is_public: bool = True


class RepairHistoryItem(BaseModel):
    from_status: str | None
    to_status: str
    note: str | None
    is_public: bool
    created_at: datetime


class RepairPublicSummary(BaseModel):
    kind: Literal["repair"] = "repair"
    reference_no: str
    device_type: str
    brand: str
    model: str
    status: str
    created_at: datetime
    updated_at: datetime
    history: list[RepairHistoryItem]


class RepairAdminResponse(BaseModel):
    id: UUID
    ticket_no: str
    device_type: str
    brand: str
    model: str
    issue_description: str
    customer_name: str
    customer_phone: str
    customer_email: str | None
    status: str
    confirmed_at: datetime
    created_at: datetime
    updated_at: datetime
    history: list[RepairHistoryItem]


# --- Guest CCTV Requests & Quotations ---


class CctvCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    property_type: PropertyType
    camera_count: int = Field(ge=1, le=200)
    site_city_area: str = Field(min_length=2, max_length=160)
    site_address: str = Field(min_length=8, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=20)
    customer_email: EmailStr | None = None
    confirmed: Literal[True]


class CctvStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: CctvStatus


class QuotationLineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=2, max_length=200)
    quantity: int = Field(ge=1, le=1000)
    unit_price_paise: int = Field(ge=0, le=100_000_000)


class QuotationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[QuotationLineItem] = Field(min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)


class QuotationResponse(BaseModel):
    id: UUID
    quote_no: str
    items: list[QuotationLineItem]
    total_paise: int
    notes: str | None
    status: str
    accepted_at: datetime | None
    created_at: datetime


class CctvPublicSummary(BaseModel):
    kind: Literal["cctv"] = "cctv"
    reference_no: str
    property_type: str
    camera_count: int
    site_city_area: str
    status: str
    created_at: datetime
    updated_at: datetime
    quotations: list[QuotationResponse]


class CctvAdminResponse(BaseModel):
    id: UUID
    reference_no: str
    property_type: str
    camera_count: int
    site_city_area: str
    site_address: str
    notes: str | None
    customer_name: str
    customer_phone: str
    customer_email: str | None
    status: str
    confirmed_at: datetime
    created_at: datetime
    updated_at: datetime
    quotations: list[QuotationResponse]


# --- Confirmed Guest Product Orders ---


class GuestOrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    quantity: int = Field(ge=1, le=50)
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=20)
    customer_email: EmailStr | None = None
    delivery_address: str = Field(min_length=8, max_length=1000)
    notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: str | None = Field(
        default=None,
        min_length=8,
        max_length=80,
        pattern=r"^[A-Za-z0-9.-]+$",
    )
    confirmed: Literal[True]


class GuestOrderBatchItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: UUID
    quantity: int = Field(ge=1, le=50)


class GuestOrderBatchCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[GuestOrderBatchItem] = Field(min_length=1, max_length=20)
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str = Field(min_length=10, max_length=20)
    customer_email: EmailStr | None = None
    delivery_address: str = Field(min_length=8, max_length=1000)
    notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: str | None = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9.-]+$",
    )
    confirmed: Literal[True]


class GuestOrderBatchResponse(BaseModel):
    group_reference_no: str
    total_paise: int
    total_quantity: int
    payment_method: str
    payment_status: str
    orders: list["GuestOrderPublicSummary"]


class OrderStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class OrderPaymentVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_status: PaymentStatus
    gpay_utr: str | None = Field(default=None, max_length=64)


class GuestOrderPublicSummary(BaseModel):
    kind: Literal["order"] = "order"
    reference_no: str
    product_name: str
    product_sku: str
    quantity: int
    unit_price_paise: int
    total_paise: int
    status: str
    payment_method: str
    payment_status: str
    created_at: datetime
    updated_at: datetime


class GuestOrderAdminResponse(BaseModel):
    id: UUID
    order_no: str
    product_id: UUID
    product_name: str
    product_sku: str
    unit_price_paise: int
    quantity: int
    total_paise: int
    customer_name: str
    customer_phone: str
    customer_email: str | None
    delivery_address: str
    notes: str | None
    status: str
    payment_method: str
    payment_status: str
    gpay_utr: str | None
    payment_verified_at: datetime | None
    confirmed_at: datetime
    created_at: datetime
    updated_at: datetime


# --- Safe Guest Reference Lookup ---


class TrackLookupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_no: str = Field(min_length=5, max_length=32)
    phone: str = Field(min_length=10, max_length=20)


class QuotationAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_no: str = Field(min_length=5, max_length=32)
    phone: str = Field(min_length=10, max_length=20)
    confirmed: Literal[True]
