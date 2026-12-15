"""The OBS plugin: its connection, the dock's login and what the dock can do.

See ``services/obs_bridge.py`` for the protocol.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from nestris_ltm.api.auth import OBS_COOKIE, Principal, is_loopback, require_scope
from nestris_ltm.api.deps import SessionDep, get_runtime
from nestris_ltm.services import audit
from nestris_ltm.services.obs_bridge import ObsBridge, ObsCommandError, ObsNotConnectedError

router = APIRouter(tags=["obs"])
ObsDep = Annotated[Principal, Depends(require_scope("obs"))]
Lang = Literal["de", "en"]


class SwitchIn(BaseModel):
    uuid: str = Field(min_length=1, max_length=64)


class AddSourceIn(BaseModel):
    item: str = Field(min_length=1, max_length=200)


class SetupIn(BaseModel):
    items: list[str] = Field(min_length=1, max_length=200)
    lang: Lang = "de"


def _bridge(request: Request) -> ObsBridge:
    return get_runtime(request).obs


async def _command(request: Request, name: str, args: dict[str, Any]) -> dict[str, Any]:
    try:
        return await _bridge(request).command(name, args)
    except ObsNotConnectedError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "OBS is not connected") from exc
    except ObsCommandError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, f"OBS: {exc}") from exc
    except TimeoutError as exc:
        raise HTTPException(status.HTTP_504_GATEWAY_TIMEOUT, "OBS did not answer") from exc


# ---------------------------------------------------------------- plugin


@router.websocket("/ws/obs")
async def plugin(websocket: WebSocket, protocol: int = 0) -> None:
    bridge: ObsBridge = websocket.app.state.runtime.obs
    scheme, _, token = websocket.headers.get("authorization", "").partition(" ")
    if not is_loopback(websocket) or scheme.lower() != "bearer" or not bridge.check_token(token):
        await websocket.close()  # before accept: HTTP 403
        return
    await bridge.serve(websocket, protocol)


@router.get("/obs/dock", include_in_schema=False, response_model=None)
async def dock(request: Request, ticket: str = "") -> RedirectResponse | HTMLResponse:
    session = _bridge(request).redeem(ticket) if is_loopback(request) else None
    if session is None:
        return HTMLResponse(
            "<p style='font:14px sans-serif;color:#ddd;background:#111;padding:16px'>"
            "Diese Seite öffnet das NestrisLTM-Bedienfeld in OBS. "
            "This page is opened by the NestrisLTM dock in OBS.</p>",
            status_code=403,
        )
    response = RedirectResponse("/#/obs-dock", status.HTTP_303_SEE_OTHER)
    response.set_cookie(OBS_COOKIE, session, httponly=True, samesite="strict", path="/")
    response.headers["Cache-Control"] = "no-store"
    return response


# ---------------------------------------------------------------- dock


@router.get("/api/obs/catalog")
async def catalog(request: Request, _: ObsDep) -> list[dict[str, Any]]:
    return [item.as_dict() for item in _bridge(request).catalog]


@router.get("/api/obs/state")
async def state(request: Request, _: ObsDep) -> dict[str, Any]:
    bridge = _bridge(request)
    current = bridge.state
    return {
        "connected": bridge.connected,
        "state": current.model_dump() if current else None,
    }


@router.post("/api/obs/switch")
async def switch(body: SwitchIn, request: Request, _: ObsDep) -> dict[str, bool]:
    """Show this OBS scene (in studio mode: in the preview)."""
    await _command(request, "switch_scene", {"uuid": body.uuid})
    return {"ok": True}


@router.post("/api/obs/add-source")
async def add_source(body: AddSourceIn, request: Request, _: ObsDep) -> dict[str, bool]:
    await _command(request, "add_source", {"item": body.item})
    return {"ok": True}


@router.get("/api/obs/setup")
async def setup_preview(request: Request, _: ObsDep, lang: Lang = "de") -> list[dict[str, Any]]:
    """What the setup would create; nothing is changed."""
    bridge = _bridge(request)
    if bridge.state is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "OBS is not connected")
    return bridge.setup_plan(lang)


@router.post("/api/obs/setup")
async def setup_apply(
    body: SetupIn, request: Request, p: ObsDep, session: SessionDep
) -> dict[str, Any]:
    """Create an OBS scene per entry. Existing scenes are never touched."""
    names = {row["item"]: row["scene_name"] for row in _bridge(request).setup_plan(body.lang)}
    unknown = [item for item in body.items if item not in names]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"unknown items: {unknown}")
    scenes = [{"item": item, "name": names[item]} for item in dict.fromkeys(body.items)]
    result = await _command(request, "create_scenes", {"scenes": scenes})
    created = [str(row.get("name")) for row in result.get("created", [])]
    if created:
        async with session.begin():
            await audit.record(
                session, actor=p.actor, action="setup", entity="obs", entity_id="scenes",
                after={"created": created},
            )  # fmt: skip
    return {"created": created}
