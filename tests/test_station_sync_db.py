"""Sync API for offline-capable stations (api/routes_station_sync.py)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from nestris_ltm.api.app import create_app
from nestris_ltm.config import DatabaseSettings, load_settings
from nestris_ltm.core.ngf import encode_file
from nestris_ltm.db.models import Event, EventHiddenGame, Game, Player
from nestris_ltm.runtime import Runtime
from nestris_ltm.services import games
from nestris_ltm.services.auth import create_api_token
from tests.payload_samples import GAME_END
from tests.test_recordings_db import game_frames

pytestmark = pytest.mark.db
STATION = "hs-1"
GAME = "hs-1-1790241008228"
URL = f"/api/stations/{STATION}"


def game(**changes: Any) -> dict[str, Any]:
    body = {**GAME_END, "game_id": GAME, "station": STATION, "player": None, "nickname": "Anna"}
    body.update(changes)
    return body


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


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:
    async with runtime.db.session() as s, s.begin():
        _, plain = await create_api_token(s, STATION, ["stations"])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(runtime)),
        base_url="http://t",
        headers={"Authorization": f"Bearer {plain}"},
    ) as c:
        yield c


async def _push(rt: Runtime, c: httpx.AsyncClient, body: dict[str, Any]) -> None:
    r = await c.put(f"{URL}/games/{body['game_id']}", json=body)
    assert r.status_code == 202, r.text
    await rt.ingest.drain()


async def _game(rt: Runtime) -> Game | None:
    async with rt.db.session() as s:
        return await s.scalar(select(Game).where(Game.external_id == GAME))


async def _nick(rt: Runtime, player_id: int | None) -> str | None:
    if player_id is None:
        return None
    async with rt.db.session() as s:
        return await s.scalar(select(Player.nickname).where(Player.id == player_id))


async def test_needs_station_scope(runtime: Runtime) -> None:
    async with runtime.db.session() as s, s.begin():
        _, plain = await create_api_token(s, "other", ["players:write"])
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(runtime)), base_url="http://t"
    ) as c:
        assert (await c.get(f"{URL}/ping")).status_code == 401
        r = await c.get(f"{URL}/ping", headers={"Authorization": f"Bearer {plain}"})
        assert r.status_code == 403


async def test_ping(client: httpx.AsyncClient) -> None:
    r = await client.get(f"{URL}/ping")
    assert r.status_code == 200
    assert r.json()["ok"] is True and r.json()["station"] == STATION


async def test_players_get_or_create_and_pull(client: httpx.AsyncClient) -> None:
    first = (await client.post(f"{URL}/players", json={"nickname": "Anna"})).json()
    again = (await client.post(f"{URL}/players", json={"nickname": "ANNA"})).json()
    assert first["created"] is True and again["created"] is False
    assert again["id"] == first["id"] and again["nickname"] == "Anna"
    assert (await client.post(f"{URL}/players", json={"nickname": "-x"})).status_code == 422

    pulled = (await client.get(f"{URL}/players")).json()
    assert [p["nickname"] for p in pulled["players"]] == ["Anna"]
    cursor = pulled["cursor"]
    empty = (await client.get(f"{URL}/players", params={"since": cursor})).json()
    assert empty == {"players": [], "cursor": cursor}
    await client.post(f"{URL}/players", json={"nickname": "Bert"})
    later = (await client.get(f"{URL}/players", params={"since": cursor})).json()
    assert [p["nickname"] for p in later["players"]] == ["Bert"]


async def test_game_push_is_idempotent_and_reassigns(
    runtime: Runtime, client: httpx.AsyncClient
) -> None:
    await _push(runtime, client, game(nickname=None))
    g = await _game(runtime)
    assert g is not None and g.status == "finished" and g.player_id is None
    assert g.score == GAME_END["score"] and g.source == "station"

    # Claimed later at the station: the same push again, now with a player.
    await _push(runtime, client, game(nickname="Anna"))
    await _push(runtime, client, game(nickname="Anna"))
    g = await _game(runtime)
    assert g is not None and await _nick(runtime, g.player_id) == "Anna"
    async with runtime.db.session() as s:
        assert len((await s.scalars(select(Game))).all()) == 1

    # The crew reassigned it at the station.
    await _push(runtime, client, game(nickname="Bert"))
    g = await _game(runtime)
    assert g is not None and await _nick(runtime, g.player_id) == "Bert"


async def test_crew_edit_on_host_wins(runtime: Runtime, client: httpx.AsyncClient) -> None:
    await _push(runtime, client, game(nickname="Anna"))
    async with runtime.db.session() as s, s.begin():
        g = await s.scalar(select(Game).where(Game.external_id == GAME))
        assert g is not None
        g.player_id, g.is_edited = None, True
    await _push(runtime, client, game(nickname="Bert"))
    await _push(runtime, client, game(deleted=True))
    g = await _game(runtime)
    assert g is not None and g.player_id is None, "edited here: neither reassigned nor deleted"


async def test_delete(runtime: Runtime, client: httpx.AsyncClient) -> None:
    await _push(runtime, client, game())
    await _push(runtime, client, game(deleted=True))
    assert await _game(runtime) is None
    await _push(runtime, client, game(deleted=True))  # again: still fine
    assert await _game(runtime) is None


async def test_old_game_does_not_close_the_live_game(
    runtime: Runtime, client: httpx.AsyncClient
) -> None:
    async with runtime.db.session() as s, s.begin():
        await games.ensure_station(s, STATION)
        s.add(Game(external_id="hs-1-live", station_id=STATION, status="live",
                   started_at=datetime(2026, 12, 1, tzinfo=UTC)))  # fmt: skip
    await _push(runtime, client, game())
    async with runtime.db.session() as s:
        status = await s.scalar(select(Game.status).where(Game.external_id == "hs-1-live"))
    assert status == "live"


async def test_flagged_game_held_in_the_event_it_was_played_in(
    runtime: Runtime, client: httpx.AsyncClient
) -> None:
    async with runtime.db.session() as s, s.begin():
        # The game (2026-09-24) was played during "Cup"; "Later" is active now.
        s.add(Event(name="Cup", slug="cup", starts_at=datetime(2026, 9, 1, tzinfo=UTC),
                    ends_at=datetime(2026, 10, 1, tzinfo=UTC)))  # fmt: skip
        s.add(Event(name="Later", slug="later", starts_at=datetime(2026, 11, 1, tzinfo=UTC),
                    is_active=True))  # fmt: skip
    await _push(runtime, client, game(cheated=1, cheat_points=10000))
    async with runtime.db.session() as s:
        held = (
            (
                await s.execute(
                    select(Event.slug).join(EventHiddenGame, EventHiddenGame.event_id == Event.id)
                )
            )
            .scalars()
            .all()
        )
    assert held == ["cup"]


async def test_mismatch_and_bad_payload(client: httpx.AsyncClient) -> None:
    r = await client.put(f"{URL}/games/other-id", json=game())
    assert r.status_code == 422
    r = await client.put(f"{URL}/games/{GAME}", json=game(nickname="!bad"))
    assert r.status_code == 422
    body = game()
    del body["valid"]
    assert (await client.put(f"{URL}/games/{GAME}", json=body)).status_code == 422


async def test_recording_follows_the_synced_game(
    runtime: Runtime, client: httpx.AsyncClient
) -> None:
    ngf = f"{URL}/games/{GAME}/ngf"
    assert (await client.put(ngf, content=encode_file(game_frames()))).status_code == 404
    await _push(runtime, client, game())
    assert (await client.put(ngf, content=encode_file(game_frames()))).status_code == 201
