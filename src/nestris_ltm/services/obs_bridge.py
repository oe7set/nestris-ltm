"""Connection to the OBS plugin (``../obs-nestrisltm``) on this PC.

The plugin opens a WebSocket to ``/ws/obs``; OBS never has to be reachable
itself. It finds port and token in ``obs-bridge.json`` in the data directory,
which is rewritten on every start (readable by this Windows user only).

Protocol 1, JSON text messages::

    plugin -> {"type": "state", "scenes": [...], "program": uuid, ...}
              {"type": "ticket"}                          ask for a dock login
              {"type": "result", "id": "7", "error": ""}  answer to a command
    server -> {"type": "catalog", "items": [...]}         first, and on change
              {"type": "ticket", "ticket": "..."}
              {"type": "command", "id": "7", "name": "switch_scene", "args": {}}

The dock is a page of the admin UI inside OBS: the plugin opens
``/obs/dock?ticket=...``, which trades the one-time ticket for a cookie.
That login (``Principal.kind == "obs"``) may do event-day work only and is
valid on this PC until NestrisLTM restarts.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import itertools
import json
import os
import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import structlog
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from nestris_ltm.core import obs_catalog
from nestris_ltm.core.obs_catalog import CatalogItem
from nestris_ltm.db.manager import DatabaseManager
from nestris_ltm.db.models import Scene

log = structlog.get_logger(__name__)

PROTOCOL = 1
CLOSE_PROTOCOL = 4426  # plugin and NestrisLTM do not match
CLOSE_BUSY = 4409  # another OBS is connected
TICKET_TTL_S = 30.0
MAX_SESSIONS = 50
CATALOG_INTERVAL_S = 2.0
COMMAND_TIMEOUT_S = 5.0


class ObsItem(BaseModel):
    id: str = Field(max_length=200)


class ObsScene(BaseModel):
    uuid: str = Field(max_length=64)
    name: str
    items: list[ObsItem] = []


class ObsState(BaseModel):
    scenes: list[ObsScene] = []
    program: str = ""
    preview: str = ""
    studio_mode: bool = False
    obs_version: str = ""
    plugin_version: str = ""


class ObsNotConnectedError(RuntimeError):
    pass


class ObsCommandError(RuntimeError):
    """The plugin could not do it; ``str(exc)`` is its error code."""


class ObsBridge:
    def __init__(
        self,
        db: DatabaseManager,
        data_dir: Path,
        port: int,
        http_started: Callable[[], bool] = lambda: True,
    ) -> None:
        self.db = db
        self.port = port
        self.path = data_dir / "obs-bridge.json"
        self.token = secrets.token_urlsafe(32)
        self.state: ObsState | None = None
        self.catalog: list[CatalogItem] = obs_catalog.build([])
        self._http_started = http_started
        self._socket: WebSocket | None = None
        self._send_lock = asyncio.Lock()
        self._tickets: dict[str, float] = {}
        self._sessions: dict[str, None] = {}  # insertion-ordered set
        self._pending: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._ids = itertools.count(1)

    @property
    def connected(self) -> bool:
        return self._socket is not None

    # ------------------------------------------------------------ bridge file

    def write_file(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"port": self.port, "token": self.token, "protocol": PROTOCOL}),
            encoding="utf-8",
        )
        if os.name != "nt":
            tmp.chmod(0o600)
        os.replace(tmp, self.path)

    def remove_file(self) -> None:
        """Only our own: a newer instance may have written the file since."""
        with contextlib.suppress(OSError, ValueError):
            if json.loads(self.path.read_text(encoding="utf-8")).get("token") == self.token:
                self.path.unlink()

    # ------------------------------------------------------------ logins

    def check_token(self, value: str) -> bool:
        return hmac.compare_digest(value.encode(), self.token.encode())

    def new_ticket(self) -> str:
        now = time.monotonic()
        self._tickets = {t: end for t, end in self._tickets.items() if end > now}
        ticket = secrets.token_urlsafe(24)
        self._tickets[ticket] = now + TICKET_TTL_S
        return ticket

    def redeem(self, ticket: str) -> str | None:
        """A session id for a valid ticket; every ticket works once."""
        end = self._tickets.pop(ticket, None)
        if end is None or end <= time.monotonic():
            return None
        session = secrets.token_urlsafe(32)
        self._sessions[session] = None
        while len(self._sessions) > MAX_SESSIONS:
            del self._sessions[next(iter(self._sessions))]
        return session

    def valid_session(self, value: str) -> bool:
        return value in self._sessions

    # ------------------------------------------------------------ catalogue

    async def load_catalog(self) -> list[CatalogItem]:
        async with self.db.session() as session:
            rows = (
                await session.execute(
                    select(Scene.id, Scene.obs_key, Scene.slug, Scene.name).order_by(Scene.name)
                )
            ).all()
        self.catalog = obs_catalog.build((r.id, r.obs_key, r.slug, r.name) for r in rows)
        return self.catalog

    def _catalog_message(self) -> dict[str, Any]:
        return {"type": "catalog", "items": [i.as_dict() for i in self.catalog]}

    async def run(self) -> None:
        """Announce ourselves once HTTP is up, then push catalogue changes."""
        while not self._http_started():  # noqa: ASYNC110 (set by uvicorn)
            await asyncio.sleep(0.1)
        try:
            self.write_file()
        except OSError as exc:
            log.warning("cannot write the OBS bridge file", path=str(self.path), error=repr(exc))
        while True:
            await asyncio.sleep(CATALOG_INTERVAL_S)
            if not self.connected or not self.db.is_ready:
                continue
            before = self.catalog
            try:
                if await self.load_catalog() != before:
                    await self._send(self._catalog_message())
            except Exception as exc:
                log.warning("OBS catalogue refresh failed", error=repr(exc))

    # ------------------------------------------------------------ connection

    async def _send(self, message: dict[str, Any]) -> None:
        socket = self._socket
        if socket is None:
            raise ObsNotConnectedError
        async with self._send_lock:
            await socket.send_json(message)

    async def serve(self, websocket: WebSocket, protocol: int) -> None:
        """One plugin connection (the route checked the token)."""
        await websocket.accept()
        if protocol != PROTOCOL:
            await websocket.close(CLOSE_PROTOCOL, "protocol mismatch")
            return
        if self._socket is not None:
            await websocket.close(CLOSE_BUSY, "another OBS is connected")
            return
        self._socket = websocket
        log.info("OBS connected")
        try:
            if self.db.is_ready:
                with contextlib.suppress(Exception):  # the fixed entries still work
                    await self.load_catalog()
            await self._send(self._catalog_message())
            while True:
                await self._receive(await websocket.receive_json())
        except (WebSocketDisconnect, ObsNotConnectedError, ValueError):
            pass
        finally:
            self._socket = None
            self.state = None
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(ObsNotConnectedError())
            self._pending.clear()
            log.info("OBS disconnected")

    async def _receive(self, message: Any) -> None:
        kind = message.get("type") if isinstance(message, dict) else None
        if kind == "state":
            try:
                self.state = ObsState.model_validate(message)
            except ValidationError as exc:
                log.warning("invalid state from the OBS plugin", error=str(exc))
        elif kind == "ticket":
            await self._send({"type": "ticket", "ticket": self.new_ticket()})
        elif kind == "result":
            future = self._pending.pop(str(message.get("id")), None)
            if future is not None and not future.done():
                future.set_result(message)

    async def command(
        self, name: str, args: dict[str, Any], timeout_s: float = COMMAND_TIMEOUT_S
    ) -> dict[str, Any]:
        """Run a command in OBS and wait for its answer."""
        if self._socket is None:
            raise ObsNotConnectedError
        command_id = str(next(self._ids))
        future: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[command_id] = future
        try:
            await self._send({"type": "command", "id": command_id, "name": name, "args": args})
            result = await asyncio.wait_for(future, timeout_s)
        finally:
            self._pending.pop(command_id, None)
        if result.get("error"):
            raise ObsCommandError(str(result["error"]))
        return result

    # ------------------------------------------------------------ setup

    def setup_plan(self, lang: str) -> list[dict[str, Any]]:
        """What the setup would do: an OBS scene per entry that is in none yet."""
        where: dict[str, str] = {}
        for scene in self.state.scenes if self.state else []:
            for item in scene.items:
                where.setdefault(item.id, scene.name)
        return [
            {
                "item": item.id,
                "group": item.group,
                "title": item.title(lang),
                "scene_name": obs_catalog.scene_name(item, lang),
                "exists_in": where.get(item.id),
            }
            for item in self.catalog
            if item.setup
        ]
