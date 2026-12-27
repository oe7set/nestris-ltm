"""Players put on a station by hand, and whose name the overlay shows."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from nestris_ltm.api.app import create_app
from nestris_ltm.db.models import Game, Player, StationAssignment
from nestris_ltm.ingest.payloads import (
    GameEndPayload,
    GameStartPayload,
    LivePayload,
    PlayerPayload,
    StatusPayload,
)
from nestris_ltm.runtime import Runtime
from nestris_ltm.services import games
from tests.payload_samples import GAME_END, GAME_START, LIVE, STATUS, dumps
from tests.test_lives import _seed, runtime  # noqa: F401 - fixture
from tests.test_scenes_db import end, make_scene

pytestmark = pytest.mark.db


@pytest.fixture
async def ids(runtime: Runtime) -> dict[str, int]:  # noqa: F811
    for n in range(1, 5):
        runtime.hub.update_status(f"st-{n}", StatusPayload.model_validate_json(dumps(STATUS)))
    return await _seed(runtime)


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:  # noqa: F811
    transport = httpx.ASGITransport(app=create_app(runtime), client=("192.168.1.50", 5000))
    headers = {"X-NestrisLTM-Shell-Token": runtime.shell_token}
    async with httpx.AsyncClient(transport=transport, base_url="http://t", headers=headers) as c:
        yield c


async def put(client: httpx.AsyncClient, station: str, **body: Any) -> httpx.Response:
    return await client.put(f"/api/regie/stations/{station}/player", json=body)


async def open_rows(rt: Runtime) -> dict[str, int]:
    async with rt.db.session() as s:
        rows = await s.execute(
            select(StationAssignment.station_id, StationAssignment.player_id).where(
                StationAssignment.ended_at.is_(None)
            )
        )
        return {station: player for station, player in rows}


def play(rt: Runtime, station: str, game: str, score: int = 1000) -> None:
    """A live frame of a game started without a card."""
    rt.hub.update_live(
        station,
        LivePayload.model_validate_json(dumps(LIVE, game_id=game, score=score, player=None)),
    )


async def start_game(rt: Runtime, station: str, game: str, at: datetime) -> None:
    payload = GameStartPayload.model_validate_json(
        dumps(GAME_START, game_id=game, station=station, player=None, started_at=at.isoformat())
    )
    async with rt.db.session() as s, s.begin():
        await games.record_game_start(s, payload)


async def end_game(
    rt: Runtime, station: str, game: str, at: datetime, ended: datetime, **more: Any
) -> None:
    payload = GameEndPayload.model_validate_json(
        dumps(GAME_END, game_id=game, station=station, started_at=at.isoformat(),
              ended_at=ended.isoformat(), **{"player": None, **more})
    )  # fmt: skip
    async with rt.db.session() as s, s.begin():
        await games.record_game_end(s, payload)


async def player_of(rt: Runtime, game: str) -> int | None:
    async with rt.db.session() as s:
        return await s.scalar(select(Game.player_id).where(Game.external_id == game))


async def test_assign_restart_and_card(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,
    ids: dict[str, int],
) -> None:
    rt = runtime
    assert (await put(client, "st-1")).status_code == 422
    assert (await put(client, "nope", nickname="X")).status_code == 404
    assert (await put(client, "st-1", player_id=99999)).status_code == 404
    r = await put(client, "st-1", player_id=ids["Alice"])
    assert r.status_code == 200, r.text
    state = rt.hub.station("st-1")
    assert (state.player_nickname, state.player_id) == ("Alice", ids["Alice"])
    assert state.player_source == "manual"
    one = (await client.get("/api/regie")).json()["stations"][0]
    assert one["player"]["name"] == "Alice" and one["manual_player"]

    # A known name is that player, an unknown one a new player.
    assert (await put(client, "st-2", nickname=" bob ")).json()["player"]["id"] == ids["Bob"]
    r = await put(client, "st-3", nickname="Neu Hier")
    async with rt.db.session() as s:
        new = await s.get(Player, r.json()["player"]["id"])
    assert new is not None and new.nickname == "Neu Hier" and new.auto_created

    # Moves along instead of sitting at two stations.
    r = await put(client, "st-4", player_id=ids["Alice"])
    assert r.json()["player"]["moved_from"] == ["st-1"]
    assert rt.hub.station("st-1").player_nickname is None

    # Restart: a fresh hub gets them back.
    for n in range(1, 5):
        rt.hub.set_manual_player(f"st-{n}", None)
    await rt.station_players.reload()
    assert rt.hub.station("st-4").player_nickname == "Alice"
    assert rt.hub.station("st-2").player_nickname == "Bob"

    # A blank card changes nothing, one with a name replaces the entry for good.
    rt.hub.update_player("st-4", PlayerPayload(present=True))
    rt.hub.set_player_nickname("st-4", None)
    assert rt.hub.station("st-4").player_nickname == "Alice"
    rt.hub.set_player_nickname("st-4", "Cara", ids["Cara"])
    assert rt.hub.station("st-4").player_source == "card"
    r = await put(client, "st-4", player_id=ids["Dan"])
    assert r.status_code == 409 and r.json()["detail"]["code"] == "card_present"
    r = await put(client, "st-1", player_id=ids["Cara"])
    assert r.status_code == 409 and r.json()["detail"]["code"] == "card_elsewhere"
    rt.hub.set_player_nickname("st-4", None)
    assert rt.hub.station("st-4").player_nickname is None
    await rt.station_players.reload()
    assert rt.hub.station("st-4").player_nickname is None
    assert set(await open_rows(rt)) == {"st-2", "st-3"}
    # Bob's card at another station: he is no longer at station 2.
    rt.hub.set_player_nickname("st-1", "Bob", ids["Bob"])
    assert rt.hub.station("st-2").player_nickname is None

    r = await client.delete("/api/regie/stations/st-3/player")
    assert r.json() == {"ok": True, "cleared": True}
    r = await client.delete("/api/regie/stations/st-3/player")
    assert r.json() == {"ok": True, "cleared": False}
    await rt.station_players.reload()
    assert await open_rows(rt) == {}


async def test_player_changes_reach_the_station(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,
    ids: dict[str, int],
) -> None:
    rt = runtime
    await put(client, "st-1", player_id=ids["Alice"])
    await client.patch(f"/api/players/{ids['Alice']}", json={"nickname": "Alicia"})
    assert rt.hub.station("st-1").player_nickname == "Alicia"
    r = await client.post(f"/api/players/{ids['Alice']}/merge", json={"into_id": ids["Bob"]})
    assert r.status_code == 200, r.text
    assert rt.hub.station("st-1").player_id == ids["Bob"]
    await client.delete(f"/api/players/{ids['Bob']}")
    assert rt.hub.station("st-1").player_nickname is None
    assert await open_rows(rt) == {}


async def test_games_count_for_the_player(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,
    ids: dict[str, int],
) -> None:
    rt = runtime
    alice, bob = ids["Alice"], ids["Bob"]
    t0 = datetime.now(UTC)
    # Entered during the game, corrected, removed and entered again.
    await start_game(rt, "st-1", "g1", t0 - timedelta(minutes=2))
    play(rt, "st-1", "g1")
    assert await player_of(rt, "g1") is None
    for name, expected in (("Alice", alice), ("Bob", bob), (None, None), ("Alice", alice)):
        if name is None:
            await client.delete("/api/regie/stations/st-1/player")
        else:
            await put(client, "st-1", nickname=name)
        assert await player_of(rt, "g1") == expected
    now = datetime.now(UTC)
    await end_game(rt, "st-1", "g1", t0 - timedelta(minutes=2), now)
    assert await player_of(rt, "g1") == alice
    async with rt.db.session() as s:
        assert not await s.scalar(select(Game.is_edited).where(Game.external_id == "g1"))

    # Entered before the game; a card in the game always wins.
    await start_game(rt, "st-1", "g2", now + timedelta(seconds=1))
    assert await player_of(rt, "g2") == alice
    await end_game(rt, "st-1", "g3", now, now + timedelta(seconds=2),
                   player={"uid": "B0B0", "name": "Bob"})  # fmt: skip
    assert await player_of(rt, "g3") == bob

    # A result delivered late belongs to whoever was there when it ended.
    async with rt.db.session() as s, s.begin():
        row = await s.scalar(select(StationAssignment).where(StationAssignment.ended_at.is_(None)))
        assert row is not None
        row.assigned_at = t0 - timedelta(hours=1)
    await put(client, "st-1", player_id=bob)
    await end_game(rt, "st-1", "late", t0 - timedelta(minutes=30), t0 - timedelta(minutes=20))
    assert await player_of(rt, "late") == alice
    await end_game(rt, "st-1", "old", t0 - timedelta(hours=3), t0 - timedelta(hours=2))
    assert await player_of(rt, "old") is None


async def test_overlay_name_and_hearts(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,
    ids: dict[str, int],
) -> None:
    rt = runtime
    await client.post("/api/tournament/active-count", json={"count": 4})
    await client.post("/api/tournament/fix")
    await make_scene(client, slug="b", name="B", layout="1v1", mode="winner_only",
                     slots=[{"slot": i, "station_id": f"st-{i + 1}"} for i in range(2)])  # fmt: skip

    def slots() -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = rt.scenes.compute_state(rt.scenes.scenes["b"])["slots"]
        return out

    # By hand: name, match and hearts, on the Stream Deck too.
    await put(client, "st-1", player_id=ids["Alice"])
    await put(client, "st-2", player_id=ids["Dan"])
    await rt.lives.auto_bind()
    assert [(s["name"], s["lives"]["current"]) for s in slots()] == [("Alice", 2), ("Dan", 2)]
    token = (await client.post("/api/tokens", json={"name": "c", "scopes": ["control"]})).json()
    deck = {"Authorization": f"Bearer {token['token']}"}
    state = (await client.get("/api/control/state", headers=deck)).json()
    assert [s["player"] for s in state["stations"][:2]] == ["Alice", "Dan"]
    assert [s["name"] for s in state["scenes"][0]["slots"]] == ["Alice", "Dan"]

    play(rt, "st-1", "a1", 5000)
    play(rt, "st-2", "d1", 3000)
    end(rt, "st-1", "a1", 5000)
    end(rt, "st-2", "d1", 3000)
    assert slots()[1]["outcome"] == "eliminated"

    # Bob sits down beside Dan's result: his name, not Dan's hearts or "out".
    rt.hub.set_player_nickname("st-2", "Bob", ids["Bob"])
    two = slots()[1]
    assert (two["name"], two["score"], two["outcome"]) == ("Bob", 3000, None)
    assert "lives" not in two and "player_id" not in two
    r = await client.post("/api/control/scenes/b/slots/1/lives/lose", headers=deck)
    assert r.status_code == 409
    # Only taken away: the last name stays, until the next round.
    rt.hub.set_player_nickname("st-2", None)
    assert slots()[1]["name"] == "Bob"
    await client.post("/api/scenes/b/rounds")
    assert slots()[1]["name"] == "Dan"  # the match says who is expected

    # Removed by hand: a wrong name does not stay.
    await put(client, "st-2", player_id=ids["Cara"])
    play(rt, "st-2", "x1")
    assert slots()[1]["name"] == "Cara"
    await client.delete("/api/regie/stations/st-2/player")
    assert slots()[1]["name"] == "Dan"
    # A name fixed in the studio still wins.
    rt.scenes.scenes["b"].slots[1].name_override = "Gast"
    rt.hub.set_player_nickname("st-2", "Bob", ids["Bob"])
    assert slots()[1]["name"] == "Gast"
