"""SQLAlchemy models for repairs, CCTV requests, quotations, guest orders, and outbox events."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class RepairRequest(Base):
    __tablename__ = "repair_requests"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    ticket_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    # Valid values: MOBILE | LAPTOP | DESKTOP_PC | PC_BUILD | EXCHANGE
    device_type: Mapped[str] = mapped_column(String(30), nullable=False)
    brand: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    issue_description: Mapped[str] = mapped_column(Text, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="SUBMITTED", server_default="SUBMITTED", index=True, nullable=False
    )
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    history: Mapped[list["RepairStatusHistory"]] = relationship(
        back_populates="repair",
        cascade="all, delete-orphan",
        order_by="RepairStatusHistory.created_at",
        lazy="selectin",
    )


class RepairStatusHistory(Base):
    __tablename__ = "repair_status_history"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    repair_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("repair_requests.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    repair: Mapped[RepairRequest] = relationship(back_populates="history")


class CctvRequest(Base):
    __tablename__ = "cctv_requests"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    reference_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    property_type: Mapped[str] = mapped_column(String(40), nullable=False)  # HOME | SHOP | OFFICE | WAREHOUSE | OTHER
    camera_count: Mapped[int] = mapped_column(Integer, nullable=False)
    site_city_area: Mapped[str] = mapped_column(String(160), nullable=False)
    site_address: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="INQUIRY", server_default="INQUIRY", index=True, nullable=False
    )
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    quotations: Mapped[list["Quotation"]] = relationship(
        back_populates="cctv_request",
        cascade="all, delete-orphan",
        order_by="Quotation.created_at.desc()",
        lazy="selectin",
    )


class Quotation(Base):
    __tablename__ = "quotations"
    __table_args__ = (CheckConstraint("total_paise >= 0", name="non_negative_quote_total"),)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    quote_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    cctv_request_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("cctv_requests.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="SENT", server_default="SENT", nullable=False)
    created_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    cctv_request: Mapped[CctvRequest] = relationship(back_populates="quotations")


class GuestOrder(Base):
    """Confirmed guest product order request with server-snapshotted pricing."""

    __tablename__ = "guest_orders"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="positive_order_qty"),
        CheckConstraint("unit_price_paise >= 0", name="non_negative_unit_price"),
        CheckConstraint("total_paise >= 0", name="non_negative_order_total"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    order_no: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    product_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    product_name: Mapped[str] = mapped_column(String(180), nullable=False)
    product_sku: Mapped[str] = mapped_column(String(80), nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="PENDING", server_default="PENDING", index=True, nullable=False
    )
    payment_method: Mapped[str] = mapped_column(String(20), default="GPAY", server_default="GPAY", nullable=False)
    payment_status: Mapped[str] = mapped_column(
        String(32),
        default="PENDING_VERIFICATION",
        server_default="PENDING_VERIFICATION",
        index=True,
        nullable=False,
    )
    gpay_utr: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payment_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_verified_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("profiles.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class OutboxEvent(Base):
    """Transactional outbox table for reliable post-commit notifications/emails."""

    __tablename__ = "outbox_events"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    event_type: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(60), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(String(100), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="PENDING", server_default="PENDING", index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
