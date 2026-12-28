"""Safe server-side image validation and pluggable storage adapter (local DEV / Supabase PROD).

Validates actual magic bytes (never trusts extensions or Content-Type headers),
restricts uploads to JPEG/PNG/WebP up to 5 MB, blocks SVG/HTML/executables,
and uses generated UUID filenames to prevent path traversal.
"""

import gc
import io
import logging
import threading
from collections import OrderedDict
from pathlib import Path
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
OPTIMIZE_MAX_DIMENSION = 1200
OPTIMIZE_SKIP_UNDER_BYTES = 180 * 1024
OPTIMIZE_WEBP_QUALITY = 78
IMAGE_CACHE_MAX_BYTES = 12 * 1024 * 1024  # 12 MB cap (safe on Render 512 MB Free tier)
IMAGE_CACHE_MAX_ITEM_BYTES = 512 * 1024  # Only cache compact optimized images <= 512 KB
SUPABASE_PATH_PREFIX = "supabase://"

# Guard against decompression-bomb attacks.
Image.MAX_IMAGE_PIXELS = 25_000_000

_image_cache_lock = threading.Lock()
_image_cache: OrderedDict[str, bytes] = OrderedDict()
_image_cache_bytes = 0

# Root media directory inside backend/ (gitignored; local development only).
MEDIA_ROOT = Path(__file__).resolve().parents[3] / "media" / "products"

_FORMAT_SPECS: dict[str, tuple[str, str]] = {
    "jpeg": ("image/jpeg", "jpg"),
    "png": ("image/png", "png"),
    "webp": ("image/webp", "webp"),
}


def detect_allowed_image_type(data: bytes) -> tuple[str, str]:
    """Inspect magic bytes and return (mime_type, ext), or raise 422 on disallowed files."""
    if not data:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Uploaded image file is empty.", status_code=422)
    if len(data) > MAX_IMAGE_BYTES:
        raise AppError(ErrorCode.PAYLOAD_TOO_LARGE, "Image exceeds the 5 MB limit.", status_code=413)

    if data.startswith(b"\xff\xd8\xff"):
        return _FORMAT_SPECS["jpeg"]
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return _FORMAT_SPECS["png"]
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return _FORMAT_SPECS["webp"]

    raise AppError(
        ErrorCode.VALIDATION_ERROR,
        "Only JPEG, PNG, and WebP images are allowed.",
        status_code=422,
    )


def optimize_image_bytes(
    data: bytes,
    *,
    mime_type: str,
    ext: str,
    max_dimension: int = OPTIMIZE_MAX_DIMENSION,
    quality: int = OPTIMIZE_WEBP_QUALITY,
) -> tuple[bytes, str, str]:
    """Resize and convert large uploaded images to compact WebP (returns original if already small)."""
    if len(data) <= OPTIMIZE_SKIP_UNDER_BYTES:
        return data, mime_type, ext

    try:
        with Image.open(io.BytesIO(data)) as raw_img:
            transposed = ImageOps.exif_transpose(raw_img)
            img = transposed.convert("RGBA" if transposed.mode in {"RGBA", "LA", "P"} else "RGB")
            if transposed is not raw_img:
                transposed.close()
            if max(img.width, img.height) > max_dimension:
                img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=quality, method=4)
            optimized = buf.getvalue()
            img.close()
            buf.close()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return data, mime_type, ext
    finally:
        gc.collect()

    if len(optimized) >= len(data):
        return data, mime_type, ext
    return optimized, "image/webp", "webp"


def _cache_get(storage_path: str) -> bytes | None:
    with _image_cache_lock:
        payload = _image_cache.get(storage_path)
        if payload is not None:
            _image_cache.move_to_end(storage_path)
        return payload


def _cache_put(storage_path: str, data: bytes) -> None:
    global _image_cache_bytes
    if len(data) > IMAGE_CACHE_MAX_ITEM_BYTES:
        return
    with _image_cache_lock:
        if storage_path in _image_cache:
            _image_cache_bytes -= len(_image_cache.pop(storage_path))
        while _image_cache and _image_cache_bytes + len(data) > IMAGE_CACHE_MAX_BYTES:
            _, evicted = _image_cache.popitem(last=False)
            _image_cache_bytes -= len(evicted)
        _image_cache[storage_path] = data
        _image_cache_bytes += len(data)


def _cache_remove(storage_path: str) -> None:
    global _image_cache_bytes
    with _image_cache_lock:
        removed = _image_cache.pop(storage_path, None)
        if removed is not None:
            _image_cache_bytes -= len(removed)


def clear_image_cache() -> None:
    """Clear in-memory product image cache (used by tests)."""
    global _image_cache_bytes
    with _image_cache_lock:
        _image_cache.clear()
        _image_cache_bytes = 0


def _is_safe_object_path(object_path: str) -> bool:
    if not object_path or object_path.startswith("/") or "\\" in object_path:
        return False
    parts = object_path.split("/")
    return all(part and part not in {".", ".."} for part in parts)


def _supabase_storage_headers(settings: Settings, *, content_type: str | None = None) -> dict[str, str]:
    if settings.supabase_secret_key is None or not settings.supabase_url:
        raise AppError(
            ErrorCode.SERVICE_UNAVAILABLE,
            "Supabase Storage is not configured on the server.",
            status_code=503,
        )
    secret = settings.supabase_secret_key.get_secret_value().strip()
    headers = {
        "apikey": secret,
    }
    # New sb_secret_* keys are NOT JWTs and must only be sent via `apikey`.
    # Legacy service_role JWTs (eyJ...) still require Authorization: Bearer.
    if secret.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {secret}"
    if content_type is not None:
        headers["Content-Type"] = content_type
        headers["x-upsert"] = "false"
    return headers


def _supabase_object_url(settings: Settings, object_path: str) -> str:
    if not settings.supabase_url or not _is_safe_object_path(object_path):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid storage object path.", status_code=422)
    base = settings.supabase_url.rstrip("/")
    bucket = quote(settings.storage_bucket_products, safe="")
    key = quote(object_path, safe="/")
    return f"{base}/storage/v1/object/{bucket}/{key}"


# --- Local disk helpers (DEV default) ---


def save_product_image_bytes(product_id: UUID, data: bytes, *, ext: str) -> str:
    """Persist validated image bytes under a generated UUID path; return relative storage path."""
    target_dir = (MEDIA_ROOT / str(product_id)).resolve()
    media_root_resolved = MEDIA_ROOT.resolve()
    if media_root_resolved not in target_dir.parents:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid upload path.", status_code=422)

    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{ext}"
    full_path = target_dir / filename
    full_path.write_bytes(data)
    return f"{product_id}/{filename}"


def resolve_image_file(storage_path: str) -> Path | None:
    """Safely resolve a stored relative path inside MEDIA_ROOT."""
    if storage_path.startswith(SUPABASE_PATH_PREFIX):
        return None
    candidate = (MEDIA_ROOT / storage_path).resolve()
    media_root_resolved = MEDIA_ROOT.resolve()
    if media_root_resolved not in candidate.parents:
        return None
    if not candidate.is_file():
        return None
    return candidate


def delete_image_file(storage_path: str) -> None:
    resolved = resolve_image_file(storage_path)
    if resolved is not None:
        resolved.unlink(missing_ok=True)


# --- Unified async storage API (dispatches by settings.storage_backend / path prefix) ---


async def save_product_image(
    settings: Settings,
    product_id: UUID,
    data: bytes,
    *,
    mime_type: str,
    ext: str,
) -> str:
    if settings.storage_backend != "supabase":
        return save_product_image_bytes(product_id, data, ext=ext)

    object_path = f"{product_id}/{uuid4().hex}.{ext}"
    url = _supabase_object_url(settings, object_path)
    headers = _supabase_storage_headers(settings, content_type=mime_type)
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            resp = await client.post(url, content=data, headers=headers)
    except httpx.HTTPError as exc:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Image storage upload failed.", status_code=503) from exc

    if resp.status_code >= 400:
        logger.warning(
            "Supabase Storage rejected upload",
            extra={
                "storageOp": "upload",
                "bucket": settings.storage_bucket_products,
                "storageStatus": resp.status_code,
                "storageError": resp.text[:300],
            },
        )
        raise AppError(
            ErrorCode.SERVICE_UNAVAILABLE,
            f"Image storage rejected the upload (HTTP {resp.status_code}). Check bucket name and server key.",
            status_code=503,
        )
    return f"{SUPABASE_PATH_PREFIX}{object_path}"


async def load_product_image_bytes(
    settings: Settings,
    storage_path: str,
    *,
    use_cache: bool = True,
) -> bytes | None:
    """Fetch image bytes from Supabase Storage for paths with the supabase:// prefix."""
    if not storage_path.startswith(SUPABASE_PATH_PREFIX):
        return None
    object_path = storage_path.removeprefix(SUPABASE_PATH_PREFIX)
    url = _supabase_object_url(settings, object_path)
    if use_cache:
        cached = _cache_get(storage_path)
        if cached is not None:
            return cached
    headers = _supabase_storage_headers(settings)
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            resp = await client.get(url, headers=headers)
    except httpx.HTTPError as exc:
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Image storage unavailable.", status_code=503) from exc

    if resp.status_code == 404:
        return None
    if resp.status_code >= 400:
        logger.warning(
            "Supabase Storage rejected download",
            extra={
                "storageOp": "download",
                "bucket": settings.storage_bucket_products,
                "storageStatus": resp.status_code,
                "storageError": resp.text[:300],
            },
        )
        raise AppError(ErrorCode.SERVICE_UNAVAILABLE, "Could not retrieve product image.", status_code=503)
    if use_cache:
        _cache_put(storage_path, resp.content)
    return resp.content


async def delete_product_image(settings: Settings, storage_path: str) -> None:
    """Best-effort deletion from whichever backend holds the object."""
    _cache_remove(storage_path)
    if not storage_path.startswith(SUPABASE_PATH_PREFIX):
        delete_image_file(storage_path)
        return
    object_path = storage_path.removeprefix(SUPABASE_PATH_PREFIX)
    if settings.supabase_secret_key is None or not settings.supabase_url or not _is_safe_object_path(object_path):
        return
    url = _supabase_object_url(settings, object_path)
    headers = _supabase_storage_headers(settings)
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            await client.delete(url, headers=headers)
    except httpx.HTTPError:
        # DB row is already deleted and audited; orphaned object cleanup can be retried out-of-band.
        return
