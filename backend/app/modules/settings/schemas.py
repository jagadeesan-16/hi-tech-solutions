"""Validated schemas for dynamic business settings and GPay payment config."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

_SAFE_PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{7,20}$")
_SAFE_UPI_RE = re.compile(r"^[A-Za-z0-9._-]{2,80}@[A-Za-z0-9.-]{2,40}$")


class PublicBusinessSettingsResponse(BaseModel):
    business_name: str
    phone: str | None
    whatsapp_number: str | None
    effective_whatsapp: str | None
    email: str | None
    address: str | None
    map_url: str | None
    service_area: str | None
    working_hours: str
    payment_method_only: str = "GPAY"
    gpay_enabled: bool
    effective_gpay_number: str | None
    gpay_upi_id: str | None
    gpay_note: str | None
    about_text: str | None
    gst_number: str | None
    warranty_policy: str | None
    privacy_notice: str | None
    terms_text: str | None
    is_approved_for_public: bool


class AdminBusinessSettingsResponse(PublicBusinessSettingsResponse):
    gpay_number: str | None
    updated_at: datetime | None


class BusinessSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_name: str | None = Field(default=None, min_length=2, max_length=140)
    phone: str | None = Field(default=None, max_length=24)
    whatsapp_number: str | None = Field(default=None, max_length=24)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=1000)
    map_url: str | None = Field(default=None, max_length=500)
    service_area: str | None = Field(default=None, max_length=200)
    working_hours: str | None = Field(default=None, min_length=3, max_length=160)
    gpay_enabled: bool | None = None
    gpay_number: str | None = Field(default=None, max_length=24)
    gpay_upi_id: str | None = Field(default=None, max_length=120)
    gpay_note: str | None = Field(default=None, max_length=300)
    about_text: str | None = Field(default=None, max_length=4000)
    gst_number: str | None = Field(default=None, max_length=32)
    warranty_policy: str | None = Field(default=None, max_length=4000)
    privacy_notice: str | None = Field(default=None, max_length=6000)
    terms_text: str | None = Field(default=None, max_length=6000)
    is_approved_for_public: bool | None = None

    @field_validator("phone", "whatsapp_number", "gpay_number", mode="before")
    @classmethod
    def validate_phone_like(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            if not _SAFE_PHONE_RE.match(cleaned):
                raise ValueError("Enter a valid phone number (digits, optional +, spaces, or hyphens only).")
            return cleaned
        raise ValueError("Invalid phone number format.")

    @field_validator("map_url", mode="before")
    @classmethod
    def validate_https_map_url(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            if not cleaned.startswith("https://"):
                raise ValueError("Map URL must start with https://.")
            return cleaned
        raise ValueError("Invalid map URL.")

    @field_validator("gpay_upi_id", mode="before")
    @classmethod
    def validate_upi_id(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            if not cleaned:
                return None
            if not _SAFE_UPI_RE.match(cleaned):
                raise ValueError("Enter a valid UPI ID (e.g., name@okaxis).")
            return cleaned
        raise ValueError("Invalid UPI ID.")

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value
