"""Schemas for ADMIN reports summary and customer purchase analytics."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class TopProductRow(BaseModel):
    product_name: str
    product_sku: str
    units_sold: int
    orders_count: int
    total_paise: int


class OrderReportRow(BaseModel):
    id: UUID
    order_no: str
    customer_name: str
    customer_phone: str
    customer_email: str | None
    delivery_address: str
    product_name: str
    product_sku: str
    quantity: int
    unit_price_paise: int
    total_paise: int
    status: str
    payment_method: str
    payment_status: str
    gpay_utr: str | None
    payment_verified_at: datetime | None
    created_at: datetime


class ReportsSummaryResponse(BaseModel):
    total_orders: int
    verified_orders: int
    pending_verification_orders: int
    verified_revenue_paise: int
    pending_revenue_paise: int
    unique_customers: int
    total_repairs: int
    open_repairs: int
    total_cctv_requests: int
    total_products: int
    low_stock_products: int
    top_products: list[TopProductRow]
    recent_orders: list[OrderReportRow]
