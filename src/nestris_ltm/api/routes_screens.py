"""Start, break and end screen for OBS: the page, its data and its settings."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from nestris_ltm.api.auth import AdminDep, CrewDep
from nestris_ltm.api.deps import get_runtime
from nestris_ltm.api.routes_scenes import overlay_page
from nestris_ltm.core.screens import ScreenId, ScreenLook, Screens
from nestris_ltm.services.screens import MAX_LOGO_BYTES, ScreenService

router = APIRouter(tags=["screens"])

_MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}


class CountdownIn(BaseModel):
    # None = no countdown.
    seconds: int | None = Field(default=None, ge=1, le=24 * 3600)


def _service(request: Request) -> ScreenService:
    return get_runtime(request).screens


def _out(settings: Screens) -> dict[str, Any]:
    return settings.model_dump(mode="json")


@router.get("/screen/{screen_id}", include_in_schema=False, response_model=None)
async def page(screen_id: ScreenId) -> FileResponse | HTMLResponse:
    return await overlay_page(screen_id)  # the same bundle; it looks at the path


@router.get("/screen-logos/{name}", include_in_schema=False)
async def logo(name: str, request: Request) -> FileResponse:
    path = _service(request).logo_path(name)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such image")
    return FileResponse(
        path,
        media_type=_MEDIA[path.suffix],
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=31536000, immutable",
        },
    )


@router.get("/api/screens/{screen_id}/state")
async def screen_state(screen_id: ScreenId, request: Request) -> dict[str, Any]:
    """Public: what the screen shows now."""
    return await _service(request).view(screen_id)


@router.get("/api/screens")
async def get_screens(request: Request, _: CrewDep) -> dict[str, Any]:
    return _out(await _service(request).settings())


@router.put("/api/screens/{screen_id}")
async def update_screen(
    screen_id: ScreenId, body: ScreenLook, request: Request, p: AdminDep
) -> dict[str, Any]:
    return _out(await _service(request).update(screen_id, body, p.actor))


@router.post("/api/screens/{screen_id}/countdown")
async def countdown(
    screen_id: ScreenId, body: CountdownIn, request: Request, p: CrewDep
) -> dict[str, Any]:
    return _out(await _service(request).countdown(screen_id, body.seconds, p.actor))


@router.post("/api/screens/logos", status_code=status.HTTP_201_CREATED)
async def add_logo(request: Request, p: AdminDep) -> dict[str, Any]:
    """The image file as the request body."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_LOGO_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "the image is larger than 5 MB")
    try:
        return _out(await _service(request).add_logo(bytes(data), p.actor))
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.delete("/api/screens/logos/{name}")
async def remove_logo(name: str, request: Request, p: AdminDep) -> dict[str, Any]:
    try:
        return _out(await _service(request).remove_logo(name, p.actor))
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such image") from exc
