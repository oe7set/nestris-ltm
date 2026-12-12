"""Event windows: games belong to events by time; an open event ends at the next one."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from nestris_ltm.api.app import create_app
from nestris_ltm.config import DatabaseSettings, load_settings
from nestris_ltm.db.models import Event, Game
from nestris_ltm.runtime import Runtime
from nestris_ltm.services import events
from nestris_ltm.services.auth import create_api_token

pytestmark = pytest.mark.db
T0 = datetime(2026, 1, 30, 14, 0, tzinfo=UTC)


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
async def admin(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:
    async with runtime.db.session() as s, s.begin():
        _, token = await create_api_token(s, "test-admin", ["admin"])
    transport = httpx.ASGITransport(app=create_app(runtime), client=("127.0.0.1", 1))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://t", headers={"Authorization": f"Bearer {token}"}
    ) as c:
        yield c


async def _setup(runtime: Runtime) -> dict[str, int]:
    """Three events: A open (ends when B starts), B with a fixed end, C open and active."""
    async with runtime.db.session() as s, s.begin():
        a = Event(name="A", slug="a", starts_at=T0)
        b = Event(name="B", slug="b", starts_at=T0 + timedelta(days=10),
                  ends_at=T0 + timedelta(days=11))  # fmt: skip
        c = Event(name="C", slug="c", starts_at=T0 + timedelta(days=20), is_active=True)
        s.add_all([a, b, c])

        def g(days: float) -> Game:
            return Game(score=1000, status="finished",
                        started_at=T0 + timedelta(days=days))  # fmt: skip

        s.add_all([g(1), g(9.9), g(10.5), g(15), g(21), g(30)])
        await s.flush()
        return {"a": a.id, "b": b.id, "c": c.id}


async def test_open_event_ends_when_the_next_starts(runtime: Runtime) -> None:
    ids = await _setup(runtime)
    async with runtime.db.session() as s:
        a, b, c = [await s.get(Event, ids[k]) for k in "abc"]
        assert a is not None and b is not None and c is not None
        assert await events.window_end(s, a) == b.starts_at
        assert await events.window_end(s, b) == b.ends_at
        assert await events.window_end(s, c) is None

        at = events.event_at
        assert (await at(s, T0 + timedelta(days=5))).id == ids["a"]  # type: ignore[union-attr]
        assert (await at(s, T0 + timedelta(days=10, hours=1))).id == ids["b"]  # type: ignore[union-attr]
        assert await at(s, T0 + timedelta(days=15)) is None  # gap after B's fixed end
        assert (await at(s, T0 + timedelta(days=40))).id == ids["c"]  # type: ignore[union-attr]
        assert await at(s, T0 - timedelta(days=1)) is None


async def test_games_list_per_event(runtime: Runtime, admin: httpx.AsyncClient) -> None:
    ids = await _setup(runtime)

    async def count(**params: object) -> int:
        r = await admin.get("/api/games", params={"limit": 500, **params})
        assert r.status_code == 200
        return int(r.json()["total"])

    assert await count(event_id=ids["a"]) == 2  # day 1 and 9.9, not B's games
    assert await count(event_id=ids["b"]) == 1
    assert await count(event_id=ids["c"]) == 2
    assert await count() == 2  # default: the active event (C)
    assert await count(all_time="true") == 6

    listed = {e["name"]: e for e in (await admin.get("/api/events")).json()}
    assert listed["A"]["games"] == 2 and listed["A"]["ends_at"] is None
    assert listed["A"]["window_end"] == listed["B"]["starts_at"]
    assert listed["B"]["window_end"] == listed["B"]["ends_at"]
    assert listed["C"]["window_end"] is None

    options = (await admin.get("/api/events/options")).json()
    assert [o["name"] for o in options] == ["C", "B", "A"]
    assert options[2]["window_end"] == listed["B"]["starts_at"]
    assert [o["is_active"] for o in options] == [True, False, False]

    active = (await admin.get("/api/events/active")).json()
    assert active["name"] == "C" and active["window_end"] is None
