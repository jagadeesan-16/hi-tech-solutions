"""One-time maintenance script to compress existing large product images into compact WebP.

Dry-run by default. Pass --apply to replace objects safely (uploads new UUID WebP first,
updates product_images DB row, commits, then deletes the old oversized object).

Usage:
  uv run python -m app.scripts.optimize_images
  uv run python -m app.scripts.optimize_images --apply
"""

import argparse
import asyncio
import selectors

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import DatabaseManager
from app.modules.catalog.models import ProductImage
from app.modules.catalog.uploads import (
    OPTIMIZE_MAX_DIMENSION,
    OPTIMIZE_WEBP_QUALITY,
    SUPABASE_PATH_PREFIX,
    delete_product_image,
    load_product_image_bytes,
    optimize_image_bytes,
    resolve_image_file,
    save_product_image,
)


async def _run(*, apply: bool, min_bytes: int) -> int:
    settings = get_settings()
    if not settings.database_url:
        print("DATABASE_URL is not configured.")
        return 1

    db = DatabaseManager(settings)
    try:
        async for session in db.session():
            stmt = (
                select(ProductImage)
                .where(ProductImage.size_bytes >= min_bytes)
                .order_by(ProductImage.size_bytes.desc())
            )
            images = list((await session.execute(stmt)).scalars().all())
            total_before = sum(i.size_bytes for i in images)
            print(f"Found {len(images)} image(s) >= {min_bytes} bytes (total {total_before / 1048576:.1f} MB).")
            if not apply:
                print("Dry-run complete. Re-run with --apply to compress and replace them safely.")
                return 0

            saved_bytes = 0
            replaced = 0
            for idx, img in enumerate(images, start=1):
                raw: bytes | None
                if img.storage_path.startswith(SUPABASE_PATH_PREFIX):
                    raw = await load_product_image_bytes(settings, img.storage_path)
                else:
                    file_path = resolve_image_file(img.storage_path)
                    raw = file_path.read_bytes() if file_path else None

                if raw is None:
                    print(f"[{idx}/{len(images)}] SKIP {img.id} (object missing)")
                    continue

                ext = "webp" if img.mime_type == "image/webp" else ("png" if img.mime_type == "image/png" else "jpg")
                new_data, new_mime, new_ext = optimize_image_bytes(
                    raw,
                    mime_type=img.mime_type,
                    ext=ext,
                    max_dimension=OPTIMIZE_MAX_DIMENSION,
                    quality=OPTIMIZE_WEBP_QUALITY,
                )
                if len(new_data) >= len(raw):
                    print(f"[{idx}/{len(images)}] SKIP {img.id} (already optimal)")
                    continue

                old_path = img.storage_path
                target_settings = (
                    settings.model_copy(update={"storage_backend": "supabase"})
                    if old_path.startswith(SUPABASE_PATH_PREFIX) and settings.storage_backend != "supabase"
                    else settings
                )
                new_path = await save_product_image(
                    target_settings,
                    img.product_id,
                    new_data,
                    mime_type=new_mime,
                    ext=new_ext,
                )
                delta = len(raw) - len(new_data)
                img.storage_path = new_path
                img.mime_type = new_mime
                img.size_bytes = len(new_data)
                await session.commit()

                await delete_product_image(settings, old_path)
                saved_bytes += delta
                replaced += 1
                print(
                    f"[{idx}/{len(images)}] OK {img.id}: "
                    f"{len(raw) / 1024:.0f} KB -> {len(new_data) / 1024:.0f} KB ({new_mime})"
                )

            print(f"Done. Replaced {replaced}/{len(images)} images; saved {saved_bytes / 1048576:.1f} MB total.")
            return 0
    finally:
        await db.dispose()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Optimize oversized product images to compact WebP.")
    parser.add_argument("--apply", action="store_true", help="Upload compressed images and update DB rows.")
    parser.add_argument("--min-bytes", type=int, default=250_000, help="Only process images >= this byte size.")
    args = parser.parse_args()
    raise SystemExit(
        asyncio.run(
            _run(apply=args.apply, min_bytes=args.min_bytes),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )
    )


if __name__ == "__main__":
    main()
