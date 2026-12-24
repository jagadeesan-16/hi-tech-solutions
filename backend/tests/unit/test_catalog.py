"""Unit and security tests for Phase 4 catalog, availability, uploads, and RBAC."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
import respx
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app
from app.modules.auth.deps import get_authorized_user, get_db_session
from app.modules.auth.models import AppRole
from app.modules.auth.service import AuthorizedUser
from app.modules.catalog.models import Product
from app.modules.catalog.service import compute_availability, slugify
from app.modules.catalog.uploads import (
    MAX_IMAGE_BYTES,
    SUPABASE_PATH_PREFIX,
    delete_product_image,
    detect_allowed_image_type,
    load_product_image_bytes,
    resolve_image_file,
    save_product_image,
)


def test_slugify_generates_clean_urls() -> None:
    assert slugify("USB-C Fast Charger 65W!") == "usb-c-fast-charger-65w"
    with pytest.raises(AppError):
        slugify("!!!@@@")


def test_compute_availability_rules() -> None:
    p = Product(
        id=uuid4(),
        name="Cable",
        slug="cable",
        sku="CAB-1",
        price_paise=29900,
        stock_quantity=10,
        reserved_quantity=0,
        track_inventory=True,
    )
    assert compute_availability(p) == "in_stock"

    p.reserved_quantity = 8
    assert compute_availability(p) == "low_stock"

    p.reserved_quantity = 10
    assert compute_availability(p) == "out_of_stock"

    p.track_inventory = False
    assert compute_availability(p) == "check_availability"


def test_detect_allowed_image_type_accepts_magic_bytes_only() -> None:
    assert detect_allowed_image_type(b"\xff\xd8\xff\xe0fakejpeg") == ("image/jpeg", "jpg")
    assert detect_allowed_image_type(b"\x89PNG\r\n\x1a\nfakepng") == ("image/png", "png")
    assert detect_allowed_image_type(b"RIFF\x00\x00\x00\x00WEBPfake") == ("image/webp", "webp")

    # Blocks SVG, HTML, executables, empty files, and >5 MB payloads.
    for bad in [
        b"",
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"<!DOCTYPE html><html></html>",
        b"MZ\x90\x00executable",
        b"\xff\xd8\xff" + b"a" * MAX_IMAGE_BYTES,
    ]:
        with pytest.raises(AppError):
            detect_allowed_image_type(bad)


def test_resolve_image_file_blocks_path_traversal() -> None:
    assert resolve_image_file("../../.env") is None
    assert resolve_image_file("../pyproject.toml") is None
    assert resolve_image_file("supabase://abc/def.png") is None


def test_config_requires_supabase_secret_when_storage_backend_supabase() -> None:
    with pytest.raises(ValueError, match="SUPABASE_SECRET_KEY"):
        Settings(
            app_env="development",
            storage_backend="supabase",
            supabase_url="https://example.supabase.co",
        )


@respx.mock
async def test_supabase_storage_upload_load_delete_and_traversal_block() -> None:
    cfg = Settings(
        app_env="development",
        storage_backend="supabase",
        storage_bucket_products="product-images",
        supabase_url="https://example.supabase.co",
        supabase_secret_key=SecretStr("sb_secret_test_only_value"),
    )
    product_id = uuid4()
    payload = b"\x89PNG\r\n\x1a\nfake"

    post_route = respx.post(url__startswith="https://example.supabase.co/storage/v1/object/product-images/").mock(
        return_value=httpx.Response(200, json={"Key": "ok"})
    )
    storage_path = await save_product_image(cfg, product_id, payload, mime_type="image/png", ext="png")
    assert storage_path.startswith(f"{SUPABASE_PATH_PREFIX}{product_id}/")
    assert post_route.called
    assert post_route.calls[0].request.headers["x-upsert"] == "false"
    assert post_route.calls[0].request.headers["apikey"] == "sb_secret_test_only_value"
    assert "authorization" not in {k.lower() for k in post_route.calls[0].request.headers.keys()}

    get_route = respx.get(url__startswith="https://example.supabase.co/storage/v1/object/product-images/").mock(
        return_value=httpx.Response(200, content=payload)
    )
    loaded = await load_product_image_bytes(cfg, storage_path)
    assert loaded == payload
    assert get_route.called

    del_route = respx.delete(url__startswith="https://example.supabase.co/storage/v1/object/product-images/").mock(
        return_value=httpx.Response(200, json={"message": "ok"})
    )
    await delete_product_image(cfg, storage_path)
    assert del_route.called

    with pytest.raises(AppError):
        await load_product_image_bytes(cfg, "supabase://../secret")


async def test_staff_cannot_create_products_or_adjust_stock() -> None:
    app = create_app(Settings(app_env="development", supabase_url="https://example.supabase.co"))
    staff_user = AuthorizedUser(
        user_id=uuid4(),
        email="staff@example.com",
        full_name="Staff",
        roles=frozenset({AppRole.STAFF}),
        is_active=True,
        aal="aal1",
    )

    async def _override_user() -> AuthorizedUser:
        return staff_user

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_authorized_user] = _override_user
    app.dependency_overrides[get_db_session] = _override_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        assert (
            await client.post(
                "/api/v1/admin/products",
                json={"name": "Case", "sku": "CASE-1", "price_paise": 49900},
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/admin/inventory/adjustments",
                json={"product_id": str(uuid4()), "delta_quantity": 5, "reason": "restock"},
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/admin/categories",
                json={"name": "Chargers"},
            )
        ).status_code == 403
