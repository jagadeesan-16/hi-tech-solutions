"""Business settings service and dynamic GPay/contact endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_ctx
from app.modules.auth.deps import get_db_session, require_admin
from app.modules.auth.service import AuthorizedUser, record_audit_log
from app.modules.settings.models import BusinessSettings
from app.modules.settings.schemas import (
    AdminBusinessSettingsResponse,
    BusinessSettingsUpdateRequest,
    PublicBusinessSettingsResponse,
)

public_settings_router = APIRouter(prefix="/public", tags=["settings"])
admin_settings_router = APIRouter(prefix="/admin", tags=["admin-settings"])

DEFAULT_WORKING_HOURS = "16 hours daily (set exact opening–closing times in Admin Settings)"


def _effective_number(primary: str | None, fallback: str | None) -> str | None:
    return primary or fallback


async def get_or_default_settings(session: AsyncSession) -> BusinessSettings:
    row = (await session.execute(select(BusinessSettings).where(BusinessSettings.id == 1))).scalar_one_or_none()
    if row is not None:
        return row
    return BusinessSettings(
        id=1,
        business_name="HI-Tech-IT-Solutions",
        working_hours=DEFAULT_WORKING_HOURS,
        gpay_enabled=True,
        is_approved_for_public=False,
    )


def _to_public(row: BusinessSettings) -> PublicBusinessSettingsResponse:
    return PublicBusinessSettingsResponse(
        business_name=row.business_name,
        phone=row.phone,
        whatsapp_number=row.whatsapp_number,
        effective_whatsapp=_effective_number(row.whatsapp_number, row.phone),
        email=row.email,
        address=row.address,
        map_url=row.map_url,
        service_area=row.service_area,
        working_hours=row.working_hours,
        payment_method_only="GPAY",
        gpay_enabled=row.gpay_enabled,
        effective_gpay_number=_effective_number(row.gpay_number, row.phone),
        gpay_upi_id=row.gpay_upi_id,
        gpay_note=row.gpay_note,
        about_text=row.about_text,
        gst_number=row.gst_number,
        warranty_policy=row.warranty_policy,
        privacy_notice=row.privacy_notice,
        terms_text=row.terms_text,
        is_approved_for_public=row.is_approved_for_public,
    )


def _to_admin(row: BusinessSettings) -> AdminBusinessSettingsResponse:
    pub = _to_public(row)
    return AdminBusinessSettingsResponse(
        **pub.model_dump(),
        gpay_number=row.gpay_number,
        updated_at=row.updated_at,
    )


@public_settings_router.get(
    "/settings",
    response_model=PublicBusinessSettingsResponse,
    summary="Get dynamic public contact, 16-hr hours, policies, and GPay payment info",
)
async def get_public_settings(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicBusinessSettingsResponse:
    return _to_public(await get_or_default_settings(session))


@admin_settings_router.get(
    "/settings",
    response_model=AdminBusinessSettingsResponse,
    summary="Get dynamic business settings (ADMIN only)",
)
async def admin_get_settings(
    _admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminBusinessSettingsResponse:
    return _to_admin(await get_or_default_settings(session))


@admin_settings_router.patch(
    "/settings",
    response_model=AdminBusinessSettingsResponse,
    summary="Update dynamic phone, WhatsApp, address, 16-hr hours, GPay number/UPI, and policies (ADMIN only)",
)
async def admin_update_settings(
    payload: BusinessSettingsUpdateRequest,
    admin: Annotated[AuthorizedUser, Depends(require_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AdminBusinessSettingsResponse:
    row = (await session.execute(select(BusinessSettings).where(BusinessSettings.id == 1))).scalar_one_or_none()
    if row is None:
        row = BusinessSettings(
            id=1,
            business_name="HI-Tech-IT-Solutions",
            working_hours=DEFAULT_WORKING_HOURS,
            gpay_enabled=True,
            is_approved_for_public=False,
        )
        session.add(row)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            cleaned = value.strip()
            setattr(row, field, cleaned or None if field not in {"business_name", "working_hours"} else cleaned)
        else:
            setattr(row, field, value)
    row.updated_by = admin.user_id

    record_audit_log(
        session,
        actor_id=admin.user_id,
        action="settings.updated",
        entity_type="business_settings",
        entity_id="1",
        summary=f"Updated dynamic business settings ({len(updates)} field(s))",
        metadata={"fields": sorted(updates.keys())},
        request_id=request_id_ctx.get(),
    )
    await session.commit()
    await session.refresh(row)
    return _to_admin(row)
