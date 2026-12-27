"""OBS plugin: catalogue, logins, commands, setup; start/break/end screens."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import WebSocketDisconnect
from sqlalchemy import select

from nestris_ltm.api.app import create_app
from nestris_ltm.config import DatabaseSettings, load_settings
from nestris_ltm.core import obs_catalog, screens
from nestris_ltm.db.models import AuditLog
from nestris_ltm.runtime import Runtime
from nestris_ltm.services.obs_bridge import (
    CLOSE_BUSY,
    CLOSE_PROTOCOL,
    PROTOCOL,
    ObsBridge,
    ObsCommandError,
    ObsNotConnectedError,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32


class FakePlugin:
    """The WebSocket as the bridge sees it, driven by the test."""

    def __init__(self) -> None:
        self.inbox: asyncio.Queue[Any] = asyncio.Queue()
        self.sent: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self.closed: int | None = None

    async def accept(self) -> None: ...

    async def close(self, code: int = 1000, reason: str = "") -> None:
        self.closed = code

    async def send_json(self, message: dict[str, Any]) -> None:
        self.sent.put_nowait(message)

    async def receive_json(self) -> Any:
        message = await self.inbox.get()
        if message is None:
            raise WebSocketDisconnect
        return message

    async def next(self, kind: str) -> dict[str, Any]:
        message = await asyncio.wait_for(self.sent.get(), 2)
        assert message["type"] == kind
        return message


class NoDb:
    is_ready = False


@pytest.fixture
def bridge(tmp_path: Path) -> ObsBridge:
    return ObsBridge(NoDb(), tmp_path, 7991)  # type: ignore[arg-type]


async def connect(bridge: ObsBridge) -> tuple[FakePlugin, asyncio.Task[None]]:
    plugin = FakePlugin()
    task = asyncio.create_task(bridge.serve(plugin, PROTOCOL))  # type: ignore[arg-type]
    await plugin.next("catalog")
    return plugin, task


STATE = {
    "type": "state",
    "program": "u1",
    "scenes": [
        {"uuid": "u1", "name": "Meine Pause", "items": [{"id": "screen:break"}]},
        {"uuid": "u2", "name": "Kamera", "items": []},
    ],
}


# ---------------------------------------------------------------- catalogue


def test_catalog_ids_are_unique_and_stable() -> None:
    items = obs_catalog.build([(3, "alt", "buehne", "Bühne")])
    ids = [i.id for i in items]
    assert len(ids) == len(set(ids))
    # Stored in OBS' scene collections.
    assert {"view:both", "view:highscore", "view:bracket", "screen:start", "screen:break",
            "screen:end"} <= set(ids)  # fmt: skip
    assert items[0].id == "scene:alt"  # not the address, which can change
    assert items[0].path == "/o/buehne"
    assert obs_catalog.scene_name(items[0], "de") == "LTM · Bühne"


# ---------------------------------------------------------------- bridge


async def test_bridge_file(bridge: ObsBridge, tmp_path: Path) -> None:
    bridge.write_file()
    data = json.loads(bridge.path.read_text(encoding="utf-8"))
    assert data == {"port": 7991, "token": bridge.token, "protocol": PROTOCOL}
    # A newer instance wrote its own: the older one leaves it alone.
    newer = ObsBridge(NoDb(), tmp_path, 7991)  # type: ignore[arg-type]
    newer.write_file()
    bridge.remove_file()
    assert bridge.path.is_file()
    newer.remove_file()
    assert not bridge.path.exists()


async def test_ticket_works_once_and_expires(
    bridge: ObsBridge, monkeypatch: pytest.MonkeyPatch
) -> None:
    ticket = bridge.new_ticket()
    session = bridge.redeem(ticket)
    assert session is not None
    assert bridge.valid_session(session)
    assert bridge.redeem(ticket) is None
    assert bridge.redeem("nonsense") is None
    late = bridge.new_ticket()
    now = time.monotonic()
    monkeypatch.setattr("nestris_ltm.services.obs_bridge.time.monotonic", lambda: now + 60)
    assert bridge.redeem(late) is None


async def test_refuses_other_protocol_and_second_obs(bridge: ObsBridge) -> None:
    old = FakePlugin()
    await bridge.serve(old, PROTOCOL + 1)  # type: ignore[arg-type]
    assert old.closed == CLOSE_PROTOCOL
    first, task = await connect(bridge)
    second = FakePlugin()
    await bridge.serve(second, PROTOCOL)  # type: ignore[arg-type]
    assert second.closed == CLOSE_BUSY
    assert bridge.connected
    first.inbox.put_nowait(None)
    await task
    assert not bridge.connected


async def test_commands(bridge: ObsBridge) -> None:
    with pytest.raises(ObsNotConnectedError):
        await bridge.command("switch_scene", {})
    plugin, task = await connect(bridge)

    call = asyncio.create_task(bridge.command("switch_scene", {"uuid": "u2"}))
    sent = await plugin.next("command")
    assert (sent["name"], sent["args"]) == ("switch_scene", {"uuid": "u2"})
    plugin.inbox.put_nowait({"type": "result", "id": sent["id"], "error": ""})
    assert (await call)["id"] == sent["id"]

    call = asyncio.create_task(bridge.command("switch_scene", {"uuid": "gone"}))
    sent = await plugin.next("command")
    plugin.inbox.put_nowait({"type": "result", "id": sent["id"], "error": "scene_not_found"})
    with pytest.raises(ObsCommandError, match="scene_not_found"):
        await call

    with pytest.raises(TimeoutError):
        await bridge.command("switch_scene", {}, timeout_s=0.05)

    # OBS closes in the middle of a command: no waiting for the timeout.
    call = asyncio.create_task(bridge.command("switch_scene", {}))
    await asyncio.sleep(0)
    plugin.inbox.put_nowait(None)
    with pytest.raises(ObsNotConnectedError):
        await asyncio.wait_for(call, 1)
    await task


async def test_setup_plan_knows_renamed_scenes(bridge: ObsBridge) -> None:
    plugin, task = await connect(bridge)
    plugin.inbox.put_nowait({"type": "state", "scenes": "garbage"})  # ignored
    plugin.inbox.put_nowait(STATE)
    plugin.inbox.put_nowait({"type": "ticket"})
    await plugin.next("ticket")  # everything before it was handled
    plan = {row["item"]: row for row in bridge.setup_plan("de")}
    assert plan["screen:break"]["exists_in"] == "Meine Pause"
    assert plan["view:bracket"]["exists_in"] is None
    assert plan["view:bracket"]["scene_name"] == "LTM · Turnierbaum"
    assert "view:bracket-transparent" not in plan
    plugin.inbox.put_nowait(None)
    await task


# ---------------------------------------------------------------- screens (pure)


def _match(round_: int, *names: str, winner: int | None = None, bound: bool = False) -> dict:
    return {
        "round": round_,
        "round_name": f"R{round_}",
        "players": [{"nickname": n} for n in names],
        "winner_id": winner,
        "bound": [{"scene_id": 1}] if bound else [],
    }


def test_next_match() -> None:
    assert screens.next_match([]) is None
    assert screens.next_match([_match(1, "A"), _match(1, "A", "B", winner=1)]) is None
    on_stage, waiting = _match(1, "A", "B", bound=True), _match(2, "C", "D")
    assert screens.next_match([on_stage, waiting]) == {"round_name": "R2", "players": ["C", "D"]}
    assert screens.next_match([on_stage]) == {"round_name": "R1", "players": ["A", "B"]}


def test_screen_settings_fill_in_defaults() -> None:
    loaded = screens.load({"screens": {"break": {"title": "Umbau"}}, "logos": ["a.png"]})
    assert loaded.screens["break"].title == "Umbau"
    assert loaded.screens["start"].title == "RETROVERSE"
    assert loaded.logos == ["a.png"]
    assert screens.load(None) == screens.defaults()


def test_image_type() -> None:
    assert screens.image_type(PNG) == "png"
    assert screens.image_type(b"\xff\xd8\xff\xe0") == "jpg"
    assert screens.image_type(b"RIFF\0\0\0\0WEBPVP8 ") == "webp"
    assert screens.image_type(b"<svg onload='x'/>") is None


# ---------------------------------------------------------------- with a database


@pytest.fixture
async def runtime(tmp_path: Path, fresh_db_settings: DatabaseSettings) -> AsyncIterator[Runtime]:
    rt = Runtime(
        load_settings(tmp_path / "none.toml", database=fresh_db_settings, data_dir=tmp_path)
    )
    await rt.db.run_bootstrap()
    try:
        yield rt
    finally:
        await rt.db.dispose()


def _client(rt: Runtime, address: str = "127.0.0.1", **kwargs: Any) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=create_app(rt), client=(address, 5000))
    return httpx.AsyncClient(transport=transport, base_url="http://test", **kwargs)


def _host(rt: Runtime) -> httpx.AsyncClient:
    return _client(rt, headers={"X-NestrisLTM-Shell-Token": rt.shell_token})


@pytest.mark.db
async def test_dock_login_has_event_day_rights_only(runtime: Runtime) -> None:
    async with _client(runtime) as dock:
        assert (await dock.get("/api/obs/state")).status_code == 401
        assert (await dock.get("/obs/dock?ticket=wrong")).status_code == 403
        ticket = runtime.obs.new_ticket()
        r = await dock.get(f"/obs/dock?ticket={ticket}")
        assert (r.status_code, r.headers["location"]) == (303, "/#/obs-dock")
        assert "httponly" in r.headers["set-cookie"].lower()
        assert "samesite=strict" in r.headers["set-cookie"].lower()
        assert (await dock.get(f"/obs/dock?ticket={ticket}")).status_code == 403

        me = (await dock.get("/api/auth/me")).json()
        assert (me["authenticated"], me["kind"], me["role"]) == (True, "obs", "helper")
        assert (await dock.get("/api/obs/state")).json() == {"connected": False, "state": None}
        assert (await dock.get("/api/scenes/states")).status_code == 200
        assert (await dock.get("/api/tournament/matches")).status_code == 200
        # Nothing that configures or deletes.
        assert (await dock.get("/api/admins")).status_code == 403
        assert (await dock.post("/api/tokens", json={"name": "x", "scopes": ["admin"]})).status_code == 403  # fmt: skip
        assert (await dock.delete("/api/scenes/1")).status_code == 403
        assert (await dock.put("/api/screens/break", json={"title": "x"})).status_code == 403
        cookie = dock.cookies["nltm_obs"]

    # The cookie is worth nothing on another computer, nor is a ticket.
    async with _client(runtime, "192.168.1.50", cookies={"nltm_obs": cookie}) as remote:
        assert (await remote.get("/api/obs/state")).status_code == 401
        ticket = runtime.obs.new_ticket()
        assert (await remote.get(f"/obs/dock?ticket={ticket}")).status_code == 403


@pytest.mark.db
async def test_setup_through_the_api(runtime: Runtime) -> None:
    async with _host(runtime) as host:
        assert (await host.get("/api/obs/setup")).status_code == 409  # OBS not connected
        await host.post("/api/scenes", json={"slug": "stage", "name": "Bühne", "layout": "1v1"})
        plugin, task = FakePlugin(), None
        task = asyncio.create_task(runtime.obs.serve(plugin, PROTOCOL))  # type: ignore[arg-type]
        items = (await plugin.next("catalog"))["items"]
        assert items[0]["id"] == "scene:stage"
        plugin.inbox.put_nowait(STATE)
        plugin.inbox.put_nowait({"type": "ticket"})
        await plugin.next("ticket")

        plan = (await host.get("/api/obs/setup?lang=en")).json()
        assert plan[0]["scene_name"] == "LTM · Bühne"
        r = await host.post("/api/obs/setup", json={"items": ["nope"]})
        assert r.status_code == 422

        call = asyncio.create_task(
            host.post("/api/obs/setup", json={"items": ["scene:stage", "view:both"], "lang": "de"})
        )
        sent = await plugin.next("command")
        assert sent["args"]["scenes"] == [
            {"item": "scene:stage", "name": "LTM · Bühne"},
            {"item": "view:both", "name": "LTM · Highscore + Turnierbaum"},
        ]
        plugin.inbox.put_nowait(
            {"type": "result", "id": sent["id"], "error": "", "created": [{"name": "LTM · Bühne"}]}
        )
        assert (await call).json() == {"created": ["LTM · Bühne"]}
        async with runtime.db.session() as s:
            entry = await s.scalar(select(AuditLog).where(AuditLog.entity == "obs"))
            assert entry is not None
            assert entry.after == {"created": ["LTM · Bühne"]}
        plugin.inbox.put_nowait(None)
        await task


@pytest.mark.db
async def test_screens_api(runtime: Runtime, tmp_path: Path) -> None:
    async with _host(runtime) as host, _client(runtime, "192.168.1.50") as public:
        r = await host.post("/api/screens/break/countdown", json={"seconds": 300})
        assert r.status_code == 200
        ends_at = r.json()["screens"]["break"]["ends_at"]
        assert ends_at is not None
        # Editing the look does not touch a running countdown.
        r = await host.put("/api/screens/break", json={"title": "Umbau", "show_highscore": False})
        assert r.json()["screens"]["break"]["ends_at"] == ends_at
        assert (await host.put("/api/screens/break", json={"titel": "x"})).status_code == 422

        shown = (await public.get("/api/screens/break/state")).json()
        assert shown["screen"]["title"] == "Umbau"
        assert shown["screen"]["ends_at"] == ends_at
        assert shown["next_match"] is None
        assert (await public.get("/api/screens/lunch/state")).status_code == 422
        assert (await public.get("/api/screens")).status_code == 401

        assert (await host.post("/api/screens/logos", content=b"<svg/>")).status_code == 422
        assert (await host.post("/api/screens/logos", content=PNG + b"\0" * (5 << 20))).status_code == 413  # fmt: skip
        assert (await public.post("/api/screens/logos", content=PNG)).status_code == 401
        name = (await host.post("/api/screens/logos", content=PNG)).json()["logos"][0]
        assert (await public.get("/api/screens/start/state")).json()["logos"] == [
            f"/screen-logos/{name}"
        ]
        image = await public.get(f"/screen-logos/{name}")
        assert (image.status_code, image.headers["content-type"]) == (200, "image/png")
        assert (await public.get("/screen-logos/..%2Fconfig.toml")).status_code == 404
        assert (await host.delete(f"/api/screens/logos/{name}")).json()["logos"] == []
        assert list((tmp_path / "screens").iterdir()) == []

    # Another start reads the same settings.
    runtime.screens._screens = None
    assert (await runtime.screens.settings()).screens["break"].title == "Umbau"
