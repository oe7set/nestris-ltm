"""Sync API for offline-capable stations (the nestris-highscore station).

Such a station runs without a host for days and pushes everything once one
is configured; see ``../nestris-highscore/docs/SYNC.md``. Machine clients
only (API token with the ``stations`` scope), every call is idempotent::

    GET  /api/stations/<station>/ping               reachable, token valid, version
    GET  /api/stations/<station>/players?since=<iso> players changed after the cursor
    POST /api/stations/<station>/players            {"nickname"} -> get-or-create
    PUT  /api/stations/<station>/games/<game_id>    game_end + nickname (+ deleted)

The game PUT goes through the durable spool like an MQTT event (only the
spool worker writes game rows) and answers 202 once the push is on disk.
The recording follows with the existing
``PUT /api/stations/<station>/games/<game_id>/ngf``, which answers 404 until
the worker stored the game; the station simply retries.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import AwareDatetime, BaseModel, ValidationError, field_validator
from sqlalchemy import select

from nestris_ltm import __version__
from nestris_ltm.api.auth import Principal, require_scope
from nestris_ltm.api.deps import SessionDep, get_runtime
from nestris_ltm.api.routes_terminal import NICKNAME_RE
from nestris_ltm.db.models import Player
from nestris_ltm.ingest.payloads import SyncedGamePayload
from nestris_ltm.ingest.service import SYNC_GAME
from nestris_ltm.services import audit, games, players

router = APIRouter(prefix="/api/stations/{station_id}", tags=["station sync"])
StationDep = Annotated[Principal, Depends(require_scope("stations"))]

MAX_BODY_BYTES = 256 * 1024


def _nickname(value: str) -> str:
    value = players.normalize_nickname(value)
    if not NICKNAME_RE.match(value):
        raise ValueError("2-15 characters: letters, digits, space . _ -")
    return value


class PlayerIn(BaseModel):
    nickname: str

    @field_validator("nickname")
    @classmethod
    def _check(cls, value: str) -> str:
        return _nickname(value)


def _player_out(p: Player) -> dict[str, Any]:
    return {
        "id": p.id,
        "nickname": p.nickname,
        "updated_at": p.updated_at.isoformat(),
        "deleted": p.deleted_at is not None,
    }


@router.get("/ping")
async def ping(station_id: str, _: StationDep, session: SessionDep) -> dict[str, Any]:
    async with session.begin():
        await games.ensure_station(session, station_id)
    return {
        "ok": True,
        "station": station_id,
        "version": __version__,
        "time": datetime.now(UTC).isoformat(),
    }


@router.get("/players")
async def changed_players(
    station_id: str,
    _: StationDep,
    session: SessionDep,
    since: Annotated[AwareDatetime | None, Query()] = None,
) -> dict[str, Any]:
    """Players changed after ``since`` (all when absent), oldest change first.

    Deleted players are included (``deleted: true``) so the station can hide
    them. ``cursor`` is the newest ``updated_at`` returned (``since`` when
    nothing changed): pass it as the next ``since``.
    """
    stmt = select(Player).order_by(Player.updated_at, Player.id)
    if since is not None:
        stmt = stmt.where(Player.updated_at > since)
    rows = (await session.scalars(stmt)).all()
    cursor = rows[-1].updated_at.isoformat() if rows else (since.isoformat() if since else None)
    return {"players": [_player_out(p) for p in rows], "cursor": cursor}


@router.post("/players")
async def get_or_create_player(
    station_id: str, body: PlayerIn, principal: StationDep, session: SessionDep
) -> dict[str, Any]:
    """The player with this nickname (case-insensitive), created if unknown."""
    async with session.begin():
        existing = await players.find_by_nickname(session, body.nickname)
        player_id = (
            existing.id if existing else await players.resolve_card(session, None, body.nickname)
        )
        if player_id is None:  # pragma: no cover - only if deleted concurrently
            raise HTTPException(status.HTTP_409_CONFLICT, "player could not be created")
        player = await session.get(Player, player_id)
        assert player is not None
        if existing is None:
            await audit.record(
                session, actor=principal.actor, action="create", entity="player",
                entity_id=player_id, after={"nickname": player.nickname, "station": station_id},
            )  # fmt: skip
        return {**_player_out(player), "created": existing is None}


@router.put("/games/{external_id}", status_code=status.HTTP_202_ACCEPTED)
async def push_game(
    station_id: str, external_id: str, request: Request, _: StationDep
) -> dict[str, Any]:
    """Queue a finished game (or its deletion) for the spool worker."""
    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "body too large")
    try:
        payload = SyncedGamePayload.model_validate_json(raw)
        if payload.nickname is not None:
            _nickname(payload.nickname)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if payload.game_id != external_id or payload.station != station_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "game_id/station do not match the URL"
        )
    runtime = get_runtime(request)
    await asyncio.to_thread(runtime.spool.append, station_id, SYNC_GAME, raw.decode())
    runtime.ingest.wake()
    return {"queued": True, "game_id": external_id, "deleted": payload.deleted}
