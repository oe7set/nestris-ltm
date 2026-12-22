"""The control room by station (``services/regie.py``, ``/api/regie``)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from nestris_ltm.api.app import create_app
from nestris_ltm.ingest.payloads import StatusPayload
from nestris_ltm.runtime import Runtime
from tests.payload_samples import STATUS, dumps
from tests.test_lives import _seed, runtime  # noqa: F401 - fixture
from tests.test_scenes_db import end, live, make_scene

pytestmark = pytest.mark.db


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:  # noqa: F811
    transport = httpx.ASGITransport(app=create_app(runtime), client=("192.168.1.50", 5000))
    headers = {"X-NestrisLTM-Shell-Token": runtime.shell_token}
    async with httpx.AsyncClient(transport=transport, base_url="http://t", headers=headers) as c:
        yield c


async def _overview(client: httpx.AsyncClient) -> tuple[dict[str, Any], dict[str, Any], Any]:
    r = await client.get("/api/regie")
    assert r.status_code == 200, r.text
    body = r.json()
    return (
        {s["id"]: s for s in body["stations"]},
        {m["match_id"]: m for m in body["matches"]},
        body["progress"],
    )


async def test_stations_matches_and_rounds(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,
) -> None:
    rt = runtime
    ids = await _seed(rt)
    for n in range(1, 5):
        payload = StatusPayload.model_validate_json(dumps(STATUS, name=f"Tisch {n}"))
        rt.hub.update_status(f"st-{n}", payload)
    rt.hub.station("st-9")  # only asked for, never reported: not a station

    # Qualifying: stations only, nobody plays against anybody.
    rt.hub.set_player_nickname("st-1", "Alice", ids["Alice"])
    stations, matches, progress = await _overview(client)
    assert list(stations) == ["st-1", "st-2", "st-3", "st-4"] and matches == {}
    one = stations["st-1"]
    assert (one["name"], one["player"]["name"], one["opponent"]) == ("Tisch 1", "Alice", None)
    assert one["round_blocked"] == "quali" and progress == {"done": 0, "total": 0}

    await client.post("/api/tournament/active-count", json={"count": 4})
    await client.post("/api/tournament/fix")
    stations, matches, progress = await _overview(client)
    # Alice is there, Dan is not; Bob and Cara play later; then final and third place.
    assert {k: m["status"] for k, m in matches.items()} == {
        "r1_m1": "missing", "r1_m2": "open", "r2_m1": "waiting", "third_place": "waiting",
    }  # fmt: skip
    assert progress == {"done": 0, "total": 4}
    assert [w["take"] for w in matches["r2_m1"]["waits_for"]] == ["winner", "winner"]
    assert [w["number"] for w in matches["third_place"]["waits_for"]] == [1, 2]
    assert matches["third_place"]["waits_for"][0]["take"] == "loser"
    one = stations["st-1"]
    assert one["opponent"] == {
        "id": ids["Dan"], "name": "Dan", "station_id": None, "station_name": None,
    }  # fmt: skip
    assert one["round_blocked"] == "no_scene"
    r = await client.post("/api/regie/stations/st-1/round", json={})
    assert r.status_code == 409

    # Two scenes show the pairs; a player view follows the first.
    slots = [{"slot": i, "station_id": f"st-{i + 1}"} for i in range(4)]
    four = await make_scene(client, name="Vier", slug="vier", layout="2x1v1", slots=slots)
    await make_scene(client, name="Zwei", slug="zwei", layout="1v1", slots=slots[:2])
    await client.post(
        f"/api/scenes/{four['id']}/player-scenes", json={"template": "player_duel_left"}
    )
    # Dan is expected at station 2, which faces station 1 and is still free.
    stations, _, _ = await _overview(client)
    assert stations["st-1"]["opponent"]["station_name"] == "Tisch 2"
    assert stations["st-1"]["scenes"] == ["Vier", "Zwei"]

    rt.hub.set_player_nickname("st-2", "Dan", ids["Dan"])
    await rt.lives.auto_bind()
    stations, matches, _ = await _overview(client)
    assert matches["r1_m1"]["status"] == "ready"
    live(rt, "st-1", "a1", 1000, name="Alice")
    live(rt, "st-2", "d1", 500, name="Dan")
    stations, matches, _ = await _overview(client)
    assert matches["r1_m1"]["status"] == "running" and stations["st-1"]["playing"]
    assert stations["st-2"]["opponent"]["name"] == "Alice"
    assert stations["st-2"]["match"]["lives"] == 2 and stations["st-2"]["round_blocked"] is None

    # New round by station: both scenes move, the other pair does not.
    end(rt, "st-2", "d1", 500)
    body = {"opponent_station_id": "st-1"}
    r = await client.post("/api/regie/stations/st-2/round", json=body)
    assert r.json() == {"ok": True, "round": 2, "scenes": ["vier", "zwei"]}
    vier = rt.scenes.scenes["vier"]
    assert [vier.group_round(g).number for g in vier.groups()] == [2, 1]
    assert rt.scenes.scenes["zwei"].group_round(0).number == 2
    r = await client.post("/api/regie/stations/st-2/reset", json=body)
    assert r.status_code == 200
    # Stations 1 and 3 face each other in no scene.
    r = await client.post("/api/regie/stations/st-1/round", json={"opponent_station_id": "st-3"})
    assert r.status_code == 409

    # Won by hand: the bracket moves on, the station still shows the result.
    rt.hub.set_player_nickname("st-1", "Alice", ids["Alice"])
    for _ in range(2):
        r = await client.post("/api/tournament/matches/r1_m1/lives",
                              json={"player_id": ids["Dan"], "action": "lose"})  # fmt: skip
        assert r.status_code == 200
    stations, matches, progress = await _overview(client)
    assert matches["r1_m1"]["status"] == "done" and progress["done"] == 1
    assert [stations[s]["match"]["result"] for s in ("st-1", "st-2")] == ["won", "lost"]
    assert len(matches["r2_m1"]["waits_for"]) == 1


async def test_match_put_on_stations_by_hand(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,
) -> None:
    rt = runtime
    ids = await _seed(rt)
    for n in (1, 2):
        rt.hub.update_status(f"st-{n}", StatusPayload.model_validate_json(dumps(STATUS)))
    await client.post("/api/tournament/active-count", json={"count": 4})
    await client.post("/api/tournament/fix")
    await make_scene(client, name="A", slug="a", layout="1v1",
                     slots=[{"slot": i, "station_id": f"st-{i + 1}"} for i in range(2)])  # fmt: skip
    r = await client.put("/api/regie/stations/st-1/match", json={"match_id": "r1_m2"})
    assert r.status_code == 200, r.text
    # Nobody has a card there: the match says who plays.
    stations, matches, _ = await _overview(client)
    assert matches["r1_m2"]["status"] == "ready"
    assert {stations[s]["player"]["name"] for s in ("st-1", "st-2")} == {"Bob", "Cara"}
    assert stations["st-1"]["manual_match"] == "r1_m2"
    # Alice puts her card down by mistake: shown, the match stays.
    rt.hub.set_player_nickname("st-1", "Alice", ids["Alice"])
    stations, _, _ = await _overview(client)
    assert stations["st-1"]["other_card"] == "Alice"
    assert stations["st-1"]["player"]["name"] in ("Bob", "Cara")
    # Unknown matches are refused; None goes back to the cards.
    r = await client.put("/api/regie/stations/st-1/match", json={"match_id": "r2_m1"})
    assert r.status_code == 400
    r = await client.put("/api/regie/stations/st-1/match", json={"match_id": None})
    assert r.status_code == 200
    stations, _, _ = await _overview(client)
    assert stations["st-1"]["player"]["name"] == "Alice"
    assert stations["st-1"]["manual_match"] is None
