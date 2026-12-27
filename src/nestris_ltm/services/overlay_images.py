"""Pictures of own overlay layouts, kept in the database (backups hold them)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from nestris_ltm.core import images
from nestris_ltm.db.models import OverlayImage, OverlayLayout


class ImageError(ValueError):
    """The picture is not accepted (``code`` for the admin UI)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class ImageInUseError(Exception):
    def __init__(self, layouts: list[str]) -> None:
        super().__init__("the image is used by layouts: " + ", ".join(layouts))
        self.layouts = layouts


_COLUMNS = (
    OverlayImage.id,
    OverlayImage.name,
    OverlayImage.media_type,
    OverlayImage.size,
    OverlayImage.created_at,
)


def _out(row: Any, used_by: list[str]) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "media_type": row.media_type,
        "size": row.size,
        "created_at": row.created_at.isoformat(),
        "used_by": used_by,
    }


async def _users(session: AsyncSession) -> dict[str, list[str]]:
    """Image id -> names of the layouts that show it."""
    out: dict[str, list[str]] = {}
    rows = await session.execute(
        select(OverlayLayout.name, OverlayLayout.definition).order_by(OverlayLayout.name)
    )
    for name, definition in rows.all():
        for image in images.used_images(definition):
            out.setdefault(image, []).append(name)
    return out


async def listing(session: AsyncSession) -> list[dict[str, Any]]:
    """All pictures without their data, newest first."""
    users = await _users(session)
    rows = await session.execute(
        select(*_COLUMNS).order_by(OverlayImage.created_at.desc(), OverlayImage.id)
    )
    return [_out(r, users.get(r.id, [])) for r in rows.all()]


async def add(session: AsyncSession, name: str, data: bytes) -> tuple[dict[str, Any], bool]:
    """Store a picture; the same file again is the one already there (False)."""
    if len(data) > images.MAX_IMAGE_BYTES:
        raise ImageError("too_large", "the image is larger than 10 MB")
    kind = images.image_type(data)
    if kind is None:
        raise ImageError("bad_type", "not a PNG, JPEG, WebP or GIF image")
    image_id = images.image_id(data)
    known = select(*_COLUMNS).where(OverlayImage.id == image_id)
    row = (await session.execute(known)).one_or_none()
    created = row is None
    if row is None:
        count = await session.scalar(select(func.count()).select_from(OverlayImage))
        if (count or 0) >= images.MAX_IMAGES:
            raise ImageError("too_many", f"no more than {images.MAX_IMAGES} images")
        await session.execute(
            insert(OverlayImage)
            .values(
                id=image_id,
                name=images.clean_name(name),
                media_type=images.MEDIA_TYPES[kind],
                size=len(data),
                data=data,
            )
            .on_conflict_do_nothing()
        )
        row = (await session.execute(known)).one()
    return _out(row, (await _users(session)).get(image_id, [])), created


async def remove(session: AsyncSession, image_id: str) -> str | None:
    """Delete a picture no layout shows; its name, None when unknown."""
    name = await session.scalar(select(OverlayImage.name).where(OverlayImage.id == image_id))
    if name is None:
        return None
    users = (await _users(session)).get(image_id)
    if users:
        raise ImageInUseError(users)
    await session.execute(delete(OverlayImage).where(OverlayImage.id == image_id))
    return name
