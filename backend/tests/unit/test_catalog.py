"""Unit and security tests for Phase 4 catalog, availability, uploads, and RBAC."""

import io
from collections.abc import AsyncIterator
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
import pytest
import respx
from PIL import Image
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
    clear_image_cache,
    delete_product_image,
    detect_allowed_image_type,
    load_product_image_bytes,
    optimize_image_bytes,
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

    clear_image_cache()
    get_route = respx.get(url__startswith="https://example.supabase.co/storage/v1/object/product-images/").mock(
        return_value=httpx.Response(200, content=payload)
    )
    loaded = await load_product_image_bytes(cfg, storage_path)
    loaded_cached = await load_product_image_bytes(cfg, storage_path)
    assert loaded == payload
    assert loaded_cached == payload
    assert get_route.call_count == 1  # Second read served from bounded LRU cache

    del_route = respx.delete(url__startswith="https://example.supabase.co/storage/v1/object/product-images/").mock(
        return_value=httpx.Response(200, json={"message": "ok"})
    )
    await delete_product_image(cfg, storage_path)
    assert del_route.called

    with pytest.raises(AppError):
        await load_product_image_bytes(cfg, "supabase://../secret")


def test_optimize_image_bytes_resizes_large_image_to_compact_webp() -> None:
    # Build a noisy 2000x1500 image large enough (>180 KB) to trigger WebP resizing.
    img = Image.effect_noise((2000, 1500), 80).convert("RGB")
    raw_buf = io.BytesIO()
    img.save(raw_buf, format="JPEG", quality=95)
    raw = raw_buf.getvalue()
    assert len(raw) > 180_000

    optimized, mime_type, ext = optimize_image_bytes(raw, mime_type="image/jpeg", ext="jpg")
    assert mime_type == "image/webp"
    assert ext == "webp"
    assert len(optimized) < len(raw)
    with Image.open(io.BytesIO(optimized)) as out_img:
        assert max(out_img.width, out_img.height) <= 1200


async def test_serve_product_image_preserves_immutable_cache_control_and_etag() -> None:
    clear_image_cache()
    cfg = Settings(
        app_env="development",
        storage_backend="supabase",
        storage_bucket_products="product-images",
        supabase_url="https://example.supabase.co",
        supabase_secret_key=SecretStr("sb_secret_test_only_value"),
    )
    app = create_app(cfg)
    img_id = uuid4()
    fake_bytes = b"\x89PNG\r\n\x1a\nfakeimg"
    fake_record = SimpleNamespace(
        id=img_id,
        storage_path=f"{SUPABASE_PATH_PREFIX}prod/test.png",
        mime_type="image/png",
        size_bytes=len(fake_bytes),
    )

    async def _override_db() -> AsyncIterator[AsyncMock]:
        yield AsyncMock()

    app.dependency_overrides[get_db_session] = _override_db
    with (
        patch("app.modules.catalog.router.get_image_record", return_value=fake_record),
        patch("app.modules.catalog.router.load_product_image_bytes", return_value=fake_bytes),
    ):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.get(f"/api/v1/catalog/images/{img_id}?v={len(fake_bytes)}")
            assert res.status_code == 200
            assert "immutable" in res.headers.get("cache-control", "")
            assert res.headers.get("cache-control") != "no-store"
            etag = res.headers["etag"]

            not_mod = await client.get(
                f"/api/v1/catalog/images/{img_id}?v={len(fake_bytes)}",
                headers={"If-None-Match": etag},
            )
            assert not_mod.status_code == 304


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
        assert (
            await client.post(
                "/api/v1/admin/products/optimize-images",
                json={"batch_size": 8, "min_bytes": 250000},
            )
        ).status_code == 403
