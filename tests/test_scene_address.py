"""A scene's address can change; former ones, rounds and OBS keep working."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from nestris_ltm.runtime import Runtime
from tests.test_scenes_db import client, end, live, make_scene, runtime  # noqa: F401 - fixtures

pytestmark = pytest.mark.db


async def move(client: httpx.AsyncClient, scene_id: int, slug: str) -> httpx.Response:  # noqa: F811
    return await client.patch(f"/api/scenes/{scene_id}/slug", json={"slug": slug})


async def test_new_address_keeps_everything(
    runtime: Runtime,  # noqa: F811
    client: httpx.AsyncClient,  # noqa: F811
) -> None:
    rt = runtime
    scene = await make_scene(client, slug="alt", name="Bühne", layout="1v1",
                             slots=[{"slot": 0, "station_id": "st-1"}])  # fmt: skip
    other = await make_scene(client, slug="other", name="Andere", layout="1v1")
    live(rt, "st-1", "g1", 5000)
    end(rt, "st-1", "g1", 6000)
    before = rt.scenes.scenes["alt"]
    overlay = before.channel.subscribe()

    for bad in ("Mit Leer", "-x", "ä", ""):
        assert (await move(client, scene["id"], bad)).status_code == 422
    r = await move(client, scene["id"], "other")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "slug_taken"
    assert (await move(client, 999, "x")).status_code == 404

    r = await move(client, scene["id"], "neu")
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["slug"], out["aliases"], out["obs_key"]) == ("neu", ["alt"], "alt")
    # The same running scene: round, result and connected overlays stay.
    after = rt.scenes.scenes["neu"]
    assert after is before and "alt" not in rt.scenes.scenes
    assert after.round.entry(0).score == 6000
    assert all(m["type"] != "scene_removed" for m in _drain(overlay))
    live(rt, "st-1", "g2", 100)  # ignored by the finished slot, but it still listens
    # An editor that was open keeps its lock: the address is not its content.
    r = await client.patch(
        f"/api/scenes/{scene['id']}",
        json={"name": "Bühne 2", "expected_updated_at": scene["updated_at"]},
    )
    assert r.status_code == 200, r.text

    # The former address opens it, everywhere.
    for slug in ("alt", "neu"):
        state = (await client.get(f"/api/scenes/{slug}/state")).json()["state"]
        assert state["scene"]["slug"] == "neu"
        assert (await client.post(f"/api/scenes/{slug}/rounds")).status_code == 200
    assert after.round.number == 3
    token = (await client.post("/api/tokens", json={"name": "c", "scopes": ["control"]})).json()
    deck = {"Authorization": f"Bearer {token['token']}"}
    r = await client.post("/api/control/scenes/alt/slots/0/reset", headers=deck)
    assert r.status_code == 200, r.text
    scenes = (await client.get("/api/control/state", headers=deck)).json()["scenes"]
    assert next(s for s in scenes if s["slug"] == "neu")["aliases"] == ["alt"]
    # OBS: same id, new path.
    item = next(i for i in await rt.obs.load_catalog() if i.id == "scene:alt")
    assert item.path == "/o/neu"

    # Taken for others until released.
    r = await client.post("/api/scenes", json={"slug": "alt", "name": "X", "layout": "1v1"})
    assert r.status_code == 409
    assert (await move(client, other["id"], "alt")).status_code == 409
    r = await client.post(f"/api/scenes/{other['id']}/duplicate", json={"slug": "alt"})
    assert r.json()["slug"] == "alt-2"

    # Survives a restart; back to the old address and away again.
    rt.scenes.scenes.clear()
    await rt.scenes.load()
    found = rt.scenes.find("alt")
    assert found is not None and found.slug == "neu"
    assert (await move(client, scene["id"], "alt")).json()["aliases"] == ["neu"]
    assert (await move(client, scene["id"], "neu")).json()["aliases"] == ["alt"]

    url = f"/api/scenes/{scene['id']}/aliases/alt"
    assert (await client.delete(f"/api/scenes/{other['id']}/aliases/alt")).status_code == 404
    assert (await client.delete(url)).json() == {"ok": True, "aliases": []}
    assert (await client.get("/api/scenes/alt/state")).status_code == 404
    # A new scene may have it, but never the OBS id of the renamed one.
    new = await make_scene(client, slug="alt", name="Neu", layout="1v1")
    assert new["obs_key"] == "alt-3"  # alt-2 is the copy above
    ids = [i.id for i in await rt.obs.load_catalog()]
    assert len(ids) == len(set(ids))


def _drain(sub: Any) -> list[dict[str, Any]]:
    out = []
    while not sub.queue.empty():
        out.append(sub.queue.get_nowait())
    return out


async def test_import_knows_former_addresses(client: httpx.AsyncClient) -> None:  # noqa: F811
    scene = await make_scene(client, slug="alt", name="Bühne", layout="1v1")
    exported = (await client.get("/api/studio/export")).json()
    await move(client, scene["id"], "neu")
    r = await client.post("/api/studio/import", json={"file": exported, "dry_run": True})
    assert r.status_code == 200, r.text
    entry = r.json()["scenes"][0]
    assert entry["status"] == "conflict" and entry["existing_name"] == "Bühne"
    assert entry["suggested_slug"] == "alt-2"
