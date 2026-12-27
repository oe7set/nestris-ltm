"""Scene studio: own overlay layouts (layout builder), export and import.

- ``GET /api/overlay-layouts/{id}`` is public: the overlay page loads the
  definition of the layout its scene uses (no secrets in a layout).
- ``GET /overlay-images/{id}`` is public too: the pictures of the layouts. An id
  is the hash of the content, so browsers keep them for good.
- Everything else needs an admin. Saving names the version it started from
  (409 ``stale`` otherwise); invalid definitions answer 422 with the errors
  per element so the builder can mark them.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from nestris_ltm.api.auth import AdminDep
from nestris_ltm.api.deps import SessionDep, get_runtime
from nestris_ltm.core import images, layout_templates
from nestris_ltm.db.models import OverlayImage, OverlayLayout, Scene
from nestris_ltm.services import audit, overlay_images, overlay_layouts, studio
from nestris_ltm.services.overlay_images import ImageError, ImageInUseError
from nestris_ltm.services.overlay_layouts import (
    InvalidLayoutError,
    LayoutInUseError,
    NoTemplateError,
    StaleVersionError,
)

router = APIRouter(tags=["studio"])


class LayoutIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)
    definition: dict[str, Any]
    # Started from this template (core/layout_templates.py): "reset" goes back to it.
    template_id: str | None = Field(default=None, max_length=32)


class LayoutUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    definition: dict[str, Any] | None = None


class LayoutCopy(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)


class EditLayoutIn(BaseModel):
    # True: a copy of a shared own layout just for this scene.
    copy_: bool = Field(default=False, alias="copy")


class ResetIn(BaseModel):
    expected_version: int = Field(ge=1)


def _stale(exc: StaleVersionError) -> HTTPException:
    return HTTPException(
        status.HTTP_409_CONFLICT, {"code": "stale", "message": str(exc), "version": exc.current}
    )


def _invalid(exc: InvalidLayoutError) -> HTTPException:
    return HTTPException(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        {"code": "invalid", "message": "the layout is not valid", "errors": exc.errors},
    )


async def _row(session: SessionDep, layout_id: str) -> OverlayLayout:
    row = await session.get(OverlayLayout, layout_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "layout not found")
    return row


async def _reload(request: Request) -> None:
    await get_runtime(request).scenes.load()  # scenes pick up the new revision


@router.get("/api/overlay-layouts")
async def list_layouts(_: AdminDep, session: SessionDep) -> list[dict[str, Any]]:
    rows = await session.scalars(select(OverlayLayout).order_by(OverlayLayout.name))
    out = []
    for row in rows:
        item = overlay_layouts.summary(row)
        item["used_by"] = await overlay_layouts.using_scenes(session, row.id)
        out.append(item)
    return out


@router.get("/api/overlay-layouts/{layout_id}")
async def get_layout(layout_id: str, session: SessionDep) -> dict[str, Any]:
    """Public: the overlay renders own layouts from this."""
    return overlay_layouts.full(await _row(session, layout_id))


@router.post("/api/overlay-layouts", status_code=status.HTTP_201_CREATED)
async def create_layout(
    body: LayoutIn, request: Request, p: AdminDep, session: SessionDep
) -> dict[str, Any]:
    async with session.begin():
        try:
            row = await overlay_layouts.create(
                session, body.name, body.description, body.definition,
                template_id=body.template_id,
            )  # fmt: skip
        except InvalidLayoutError as exc:
            raise _invalid(exc) from exc
        await audit.record(
            session, actor=p.actor, action="create", entity="layout", entity_id=row.id,
            after={"name": row.name},
        )  # fmt: skip
        out = overlay_layouts.full(row)
    await _reload(request)
    return out


@router.put("/api/overlay-layouts/{layout_id}")
async def update_layout(
    layout_id: str, body: LayoutUpdate, request: Request, p: AdminDep, session: SessionDep
) -> dict[str, Any]:
    async with session.begin():
        row = await _row(session, layout_id)
        before = {"name": row.name, "version": row.version}
        try:
            row = await overlay_layouts.update(
                session, row, expected_version=body.expected_version, name=body.name,
                description=body.description, definition=body.definition,
            )  # fmt: skip
        except StaleVersionError as exc:
            raise _stale(exc) from exc
        except InvalidLayoutError as exc:
            raise _invalid(exc) from exc
        except ValueError as exc:
            raise HTTPException(
                status.HTTP_409_CONFLICT, {"code": "in_use", "message": str(exc)}
            ) from exc
        await audit.record(
            session, actor=p.actor, action="update", entity="layout", entity_id=row.id,
            before=before, after={"name": row.name, "version": row.version},
        )  # fmt: skip
        out = overlay_layouts.full(row)
    await _reload(request)
    return out


@router.post("/api/overlay-layouts/{layout_id}/duplicate", status_code=status.HTTP_201_CREATED)
async def duplicate_layout(
    layout_id: str, body: LayoutCopy, request: Request, p: AdminDep, session: SessionDep
) -> dict[str, Any]:
    async with session.begin():
        src = await _row(session, layout_id)
        try:
            row = await overlay_layouts.create(
                session, body.name or f"{src.name} (Kopie)", src.description, src.definition
            )
        except InvalidLayoutError as exc:
            raise _invalid(exc) from exc
        await audit.record(
            session, actor=p.actor, action="create", entity="layout", entity_id=row.id,
            after={"duplicate_of": src.id, "name": row.name},
        )  # fmt: skip
        out = overlay_layouts.full(row)
    await _reload(request)
    return out


@router.delete("/api/overlay-layouts/{layout_id}")
async def delete_layout(
    layout_id: str, request: Request, p: AdminDep, session: SessionDep
) -> dict[str, bool]:
    async with session.begin():
        row = await _row(session, layout_id)
        try:
            await overlay_layouts.delete(session, row)
        except LayoutInUseError as exc:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                {"code": "in_use", "message": str(exc), "scenes": exc.scenes},
            ) from exc
        await audit.record(
            session, actor=p.actor, action="delete", entity="layout", entity_id=layout_id,
            before={"name": row.name},
        )  # fmt: skip
    await _reload(request)
    return {"ok": True}


@router.post("/api/overlay-layouts/{layout_id}/reset")
async def reset_layout(
    layout_id: str, body: ResetIn, request: Request, p: AdminDep, session: SessionDep
) -> dict[str, Any]:
    """Back to the template the layout was made from."""
    async with session.begin():
        row = await _row(session, layout_id)
        try:
            row = await overlay_layouts.reset_to_template(
                session, row, expected_version=body.expected_version
            )
        except StaleVersionError as exc:
            raise _stale(exc) from exc
        except NoTemplateError as exc:
            raise HTTPException(
                status.HTTP_409_CONFLICT, {"code": "no_template", "message": str(exc)}
            ) from exc
        await audit.record(
            session, actor=p.actor, action="update", entity="layout", entity_id=row.id,
            after={"reset_to": row.template_id, "version": row.version},
        )  # fmt: skip
        out = overlay_layouts.full(row)
    await _reload(request)
    return out


@router.post("/api/scenes/{scene_id}/edit-layout")
async def edit_scene_layout(
    scene_id: int, body: EditLayoutIn, request: Request, p: AdminDep, session: SessionDep
) -> dict[str, Any]:
    """Make a scene's layout editable: a built-in one becomes an own layout from
    its template; ``copy`` gives the scene its own copy of a shared layout."""
    async with session.begin():
        scene = await session.get(Scene, scene_id)
        if scene is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "scene not found")
        before = scene.layout
        try:
            row = await overlay_layouts.own_layout_for(session, scene, copy=body.copy_)
        except NoTemplateError as exc:
            raise HTTPException(
                status.HTTP_409_CONFLICT, {"code": "no_template", "message": str(exc)}
            ) from exc
        if scene.layout != before:
            await audit.record(
                session, actor=p.actor, action="update", entity="scene", entity_id=scene.id,
                before={"layout": before}, after={"layout": scene.layout},
            )  # fmt: skip
        await session.refresh(scene)
        out = {
            "scene": {"id": scene.id, "layout": scene.layout,
                      "updated_at": scene.updated_at.isoformat() if scene.updated_at else None},
            "layout": overlay_layouts.full(row),
        }  # fmt: skip
    await _reload(request)
    return out


# ---------------------------------------------------------------- pictures


@router.get("/overlay-images/{image_id}", include_in_schema=False)
async def image(image_id: str, session: SessionDep) -> Response:
    row = await session.get(OverlayImage, image_id) if images.ID_RE.fullmatch(image_id) else None
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such image")
    return Response(
        row.data,
        media_type=row.media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=31536000, immutable",
        },
    )


@router.get("/api/studio/images")
async def list_images(_: AdminDep, session: SessionDep) -> list[dict[str, Any]]:
    return await overlay_images.listing(session)


@router.post("/api/studio/images", status_code=status.HTTP_201_CREATED)
async def add_image(
    request: Request, p: AdminDep, session: SessionDep, name: str = "image"
) -> dict[str, Any]:
    """The image file as the request body; a known file answers with the stored one."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > images.MAX_IMAGE_BYTES:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                {"code": "too_large", "message": "the image is larger than 10 MB"},
            )
    try:
        async with session.begin():
            out, created = await overlay_images.add(session, name, bytes(data))
            if created:
                await audit.record(
                    session, actor=p.actor, action="create", entity="overlay_image",
                    entity_id=out["id"], after={"name": out["name"], "size": out["size"]},
                )  # fmt: skip
    except ImageError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, {"code": exc.code, "message": str(exc)}
        ) from exc
    return out


@router.delete("/api/studio/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_image(image_id: str, p: AdminDep, session: SessionDep) -> None:
    try:
        async with session.begin():
            name = await overlay_images.remove(session, image_id)
            if name is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "no such image")
            await audit.record(
                session, actor=p.actor, action="delete", entity="overlay_image",
                entity_id=image_id, before={"name": name},
            )  # fmt: skip
    except ImageInUseError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"code": "in_use", "message": str(exc), "layouts": exc.layouts},
        ) from exc


# ---------------------------------------------------------------- export / import


def _ids(raw: str | None) -> list[str] | None:
    if raw is None:
        return None
    return [x for x in (part.strip() for part in raw.split(",")) if x][:500]


@router.get("/api/studio/templates")
async def templates(_: AdminDep) -> list[dict[str, Any]]:
    """Starting points of new scenes and layouts (valid definitions)."""
    return [t.as_dict() for t in layout_templates.TEMPLATES]


@router.get("/api/studio/export")
async def export(
    _: AdminDep, session: SessionDep, scenes: str | None = None, layouts: str | None = None
) -> JSONResponse:
    """Download the look of scenes (``scenes=1,2``; none = all) and layouts."""
    scene_ids = _ids(scenes)
    try:
        ids = [int(x) for x in scene_ids] if scene_ids is not None else None
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "scene ids are numbers") from exc
    if ids is None and layouts is not None:
        ids = []  # only layouts were asked for
    try:
        data = await studio.export(session, ids, _ids(layouts))
    except studio.ExportTooLargeError as exc:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, str(exc)) from exc
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    return JSONResponse(
        data,
        headers={
            "Content-Disposition": f'attachment; filename="nestrisltm-{stamp}.nltm-scenes.json"'
        },
    )


class ImportIn(BaseModel):
    file: dict[str, Any]
    dry_run: bool = True
    scenes: dict[str, studio.SceneDecision] = Field(default_factory=dict)
    layouts: dict[str, studio.LayoutDecision] = Field(default_factory=dict)


def _read_import(raw: bytes) -> tuple[ImportIn, studio.ExportFile]:
    body = ImportIn.model_validate(json.loads(raw))
    return body, studio.parse_file(body.file)


@router.post("/api/studio/import")
async def import_(request: Request, p: AdminDep, session: SessionDep) -> dict[str, Any]:
    """Dry run (default) reports per entry; ``dry_run: false`` imports, all or nothing."""
    declared = request.headers.get("content-length")
    if declared and int(declared) > studio.MAX_BYTES + 64 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "file larger than 40 MB")
    raw = await request.body()
    if len(raw) > studio.MAX_BYTES + 64 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "file larger than 40 MB")
    try:
        # Up to 40 MB with pictures: not on the event loop.
        body, file = await asyncio.to_thread(_read_import, raw)
    except (json.JSONDecodeError, ValidationError, studio.ImportError_) as exc:
        message = str(exc) if isinstance(exc, studio.ImportError_) else "not a valid import request"
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, {"code": "invalid_file", "message": message}
        ) from exc
    if body.dry_run:
        return await studio.analyze(session, file)
    try:
        async with session.begin():
            result = await studio.apply(session, file, body.scenes, body.layouts, p.actor)
    except studio.ImportError_ as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"code": "import_failed", "message": str(exc)}
        ) from exc
    except (ValueError, StaleVersionError) as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"code": "import_failed", "message": str(exc)}
        ) from exc
    await _reload(request)
    return result
