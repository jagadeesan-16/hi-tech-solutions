"""Safe server-side image validation and local storage adapter (Phase 4).

Validates actual magic bytes (never trusts extensions or Content-Type headers),
restricts uploads to JPEG/PNG/WebP up to 5 MB, blocks SVG/HTML/executables,
and uses generated UUID filenames to prevent path traversal.
"""

from pathlib import Path
from uuid import UUID, uuid4

from app.core.errors import AppError, ErrorCode

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB

# Root media directory inside backend/ (gitignored).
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
