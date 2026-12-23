"""SQLAlchemy model for dynamic business_settings (singleton row)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class BusinessSettings(Base):
    """Dynamic store profile, contact, 16-hr working hours, policies, and GPay config."""

    __tablename__ = "business_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    business_name: Mapped[str] = mapped_column(
        String(140), default="HI-Tech Solutions", server_default="HI-Tech Solutions", nullable=False
    )
    phone: Mapped[str | None] = mapped_column(String(24), nullable=True)
    whatsapp_number: Mapped[str | None] = mapped_column(String(24), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    map_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    service_area: Mapped[str | None] = mapped_column(String(200), nullable=True)
    working_hours: Mapped[str] = mapped_column(
        String(160),
        default="16 hours daily (set exact opening–closing times in Admin Settings)",
        server_default="16 hours daily (set exact opening–closing times in Admin Settings)",
        nullable=False,
    )
    gpay_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    gpay_number: Mapped[str | None] = mapped_column(String(24), nullable=True)
    gpay_upi_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    gpay_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    about_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    gst_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    warranty_policy: Mapped[str | None] = mapped_column(Text, nullable=True)
    privacy_notice: Mapped[str | None] = mapped_column(Text, nullable=True)
    terms_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_approved_for_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    updated_by: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
