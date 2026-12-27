"""The address (slug) of a scene: ``/o/<slug>``.

It can be changed in the studio. The former addresses (``scene_aliases``)
keep working, so nothing has to be touched in OBS or on the Stream Deck, and
no other scene can take one of them until it is released. ``Scene.obs_key``
never changes: it is the id of the scene in the OBS catalogue.
"""

from __future__ import annotations

import re

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from nestris_ltm.db.models import Scene, SceneAlias

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


async def find(session: AsyncSession, slug: str) -> Scene | None:
    """The scene at an address, also a former one."""
    scene: Scene | None = await session.scalar(select(Scene).where(Scene.slug == slug))
    if scene is None:
        scene = await session.scalar(
            select(Scene)
            .join(SceneAlias, SceneAlias.scene_id == Scene.id)
            .where(SceneAlias.slug == slug)
        )
    return scene


async def free_slug(session: AsyncSession, wanted: str, taken: set[str] | None = None) -> str:
    """``wanted`` or ``wanted-2``, ``wanted-3`` … (max 64 characters)."""
    base = wanted[:60].rstrip("-") or "scene"
    candidate, n = base, 1
    while candidate in (taken or ()) or await find(session, candidate) is not None:
        n += 1
        candidate = f"{base}-{n}"
    return candidate


async def new_key(session: AsyncSession, slug: str) -> str:
    """``obs_key`` of a new scene: its slug, unless a renamed scene has that key."""
    candidate, n = slug, 1
    while await session.scalar(select(Scene.id).where(Scene.obs_key == candidate)) is not None:
        n += 1
        candidate = f"{slug[:58]}-{n}"
    return candidate


async def aliases(session: AsyncSession, scene_id: int) -> list[str]:
    rows = await session.scalars(
        select(SceneAlias.slug)
        .where(SceneAlias.scene_id == scene_id)
        .order_by(SceneAlias.created_at, SceneAlias.slug)
    )
    return list(rows)


async def rename(session: AsyncSession, scene: Scene, slug: str) -> None:
    """Give a scene a new address; the old one becomes a former address."""
    old = scene.slug
    alias = await session.get(SceneAlias, slug)
    if alias is not None:  # back to one of its own former addresses
        await session.delete(alias)
    await session.flush()
    # updated_at guards the editor's content (409 "stale"): an address is none.
    await session.execute(
        update(Scene).where(Scene.id == scene.id).values(slug=slug, updated_at=Scene.updated_at)
    )
    await session.execute(
        insert(SceneAlias).values(slug=old, scene_id=scene.id, created_at=func.now())
    )
    await session.refresh(scene)
