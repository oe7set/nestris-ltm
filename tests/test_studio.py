"""Scene studio: settings and layout validation, migration 0007, layout API."""

from __future__ import annotations

import base64
import copy
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from nestris_ltm.api.app import create_app
from nestris_ltm.config import DatabaseSettings, load_settings
from nestris_ltm.core import images, layout_templates
from nestris_ltm.core import overlay_layout as ol
from nestris_ltm.core import scene_settings as ss
from nestris_ltm.core.layouts import LAYOUTS
from nestris_ltm.db.bootstrap import alembic_config, ensure_database, migrate
from nestris_ltm.db.models import Station
from nestris_ltm.runtime import Runtime

# ---------------------------------------------------------------- settings


def test_settings_default_to_nes_and_are_strict() -> None:
    assert ss.SceneSettings().style == "nes"
    stored = ss.from_client(
        {"style": "modern", "title": "  Finale  ", "theme": {"accent": "#FFaa00"}}
    ).stored()
    assert stored["style"] == "modern" and stored["title"] == "Finale"
    assert stored["theme"] == {"accent": "#FFaa00"}
    for bad in (
        {"bogus": 1},
        {"style": "neon"},
        {"theme": {"accent": "red"}},
        {"theme": {"unknown": "#000000"}},
        {"show": {"everything": False}},
        {"title": "x" * 65},
    ):
        with pytest.raises(ValueError):
            ss.from_client(bad)
    # A client never sets the replay; the scene's one is kept.
    kept = ss.from_client({"replay": {"game_id": 666}}, keep_replay={"game_id": 1})
    assert kept.replay == {"game_id": 1}
    assert "replay" not in kept.appearance()


def test_normalize_keeps_what_is_valid() -> None:
    settings, dropped = ss.normalize(
        {"style": "modern", "lang": "xx", "foo": True, "theme": {"accent": "#00ff00", "bad": "no"},
         "show": "nope", "camera_frames": True}
    )  # fmt: skip
    assert settings.style == "modern" and settings.lang == "de" and settings.camera_frames
    assert settings.theme.accent == "#00ff00" and settings.theme.bad is None
    assert sorted(dropped) == ["foo", "lang", "show", "theme.bad"]
    assert ss.normalize(None)[0].style == "nes"  # nothing stored: the NES standard


# ---------------------------------------------------------------- layout definitions

VALID: dict[str, Any] = {
    "schema": 1,
    "slots": 2,
    "pairs": [[0, 1]],
    "elements": [
        {"id": "cam0", "type": "camera", "slot": 0, "x": 0, "y": 0, "w": 400, "h": 900},
        {"id": "board0", "type": "board", "slot": 0, "x": 600, "y": 80, "w": 360, "h": 720},
        {"id": "score0", "type": "stat", "slot": 0, "x": 410, "y": 80, "w": 180, "h": 90,
         "props": {"field": "score"}},
        {"id": "board1", "type": "board", "slot": 1, "x": 980, "y": 80, "w": 360, "h": 720},
        {"id": "vs", "type": "versus", "pair": 0, "x": 760, "y": 820, "w": 400, "h": 200},
        {"id": "round", "type": "round", "pair": 0, "x": 860, "y": 10, "w": 200, "h": 50},
        {"id": "txt", "type": "text", "x": 10, "y": 1000, "w": 600, "h": 60,
         "props": {"text": "Retroverse 2026", "size": 32}},
    ],
}  # fmt: skip


def test_valid_definition_is_normalized() -> None:
    d = ol.parse(VALID)
    dumped = d.dump()
    assert dumped["schema"] == 1 and dumped["canvas"] == {"w": 1920, "h": 1080}
    score = next(e for e in dumped["elements"] if e["id"] == "score0")
    assert score["props"] == {"field": "score", "show_label": True, "align": "left"}
    assert ol.parse(dumped).dump() == dumped  # stable round trip
    layout = ol.to_layout("abc", "Test", "", d)
    assert layout.id == "custom:abc" and layout.slots == 2 and layout.pairs == ((0, 1),)


def test_frame_prop_is_optional_and_checked() -> None:
    data = copy.deepcopy(VALID)
    data["elements"][2]["props"]["frame"] = "none"
    score = next(e for e in ol.parse(data).dump()["elements"] if e["id"] == "score0")
    assert score["props"]["frame"] == "none"
    # Absent stays absent: stored definitions are unchanged.
    assert all("frame" not in e["props"] for e in ol.parse(VALID).dump()["elements"])
    data["elements"][2]["props"]["frame"] = "glow"
    with pytest.raises(ValueError, match="frame"):
        ol.parse(data)


def test_text_size_props_are_optional_and_checked() -> None:
    data = copy.deepcopy(VALID)
    data["elements"][2]["props"].update(text_mode="fixed", text_size=32, chars=9)
    score = next(e for e in ol.parse(data).dump()["elements"] if e["id"] == "score0")
    assert {"text_mode": "fixed", "text_size": 32, "chars": 9}.items() <= score["props"].items()
    assert all(
        not {"text_mode", "text_size", "chars", "rows"} & e["props"].keys()
        for e in ol.parse(VALID).dump()["elements"]
    )
    for bad in ({"text_mode": "huge"}, {"text_size": 4}, {"chars": 0}):
        broken = copy.deepcopy(VALID)
        broken["elements"][2]["props"].update(bad)
        with pytest.raises(ValueError):
            ol.parse(broken)


def _broken(change: Any) -> dict[str, Any]:
    data = copy.deepcopy(VALID)
    change(data)
    return data


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["elements"].append(dict(d["elements"][0])), "used twice"),
        (lambda d: d["elements"][1].update(slot=5), "does not exist"),
        (lambda d: d["elements"][1].pop("slot"), "needs a slot"),
        (lambda d: d["elements"][4].update(pair=3), "does not exist"),
        (lambda d: d["elements"][6].update(slot=0), "takes no slot"),
        (lambda d: d["elements"][2]["props"].update(field="money"), "field"),
        (lambda d: d["elements"][2]["props"].update(evil="<script>"), "evil"),
        (lambda d: d["elements"][0].update(x=5000), "x"),
        (lambda d: d["elements"][0].update(w=2), "w"),
        (lambda d: d.update(pairs=[[0, 1], [1, 0]]), "at most one pair"),
        (lambda d: d.update(pairs=[[0, 3]]), "beyond"),
        (lambda d: d.update(slots=9), "slots"),
        (lambda d: d.update(schema=2), "not supported"),
        (lambda d: d.update(canvas={"w": 1280, "h": 720}), "canvas"),
        (lambda d: d.update(extra=True), "extra"),
        (lambda d: d["elements"].extend(
            {"id": f"t{i}", "type": "text", "x": 0, "y": 0, "w": 10, "h": 10, "props": {"text": "x"}}
            for i in range(300)), "300"),
    ],
)  # fmt: skip
def test_invalid_definitions_are_rejected(change: Any, message: str) -> None:
    with pytest.raises(ValueError) as err:
        ol.parse(_broken(change))
    assert message in str(err.value)


@pytest.mark.parametrize("template", layout_templates.TEMPLATES, ids=lambda t: t.id)
def test_templates_are_valid_and_on_stage(template: layout_templates.Template) -> None:
    definition = ol.parse(template.definition())
    ids = [e.id for e in definition.elements]
    assert len(ids) == len(set(ids)) and ids
    for e in definition.elements:
        assert e.x >= 0 and e.x + e.w <= ol.CANVAS_W, e.id
        assert e.y >= 0 and e.y + e.h <= ol.CANVAS_H, e.id
    # Every slot shows a board (a lower third only the scores); pair elements
    # name existing pairs.
    shown = {e.slot for e in definition.elements if e.type == "board"}
    if not shown:
        assert "lower" in template.id
        shown = {e.slot for e in definition.elements if e.props.get("field") == "score"}
    assert shown == set(range(definition.slots))
    versus = {e.pair for e in definition.elements if e.type == "versus"}
    assert versus <= set(range(len(definition.pairs)))


# ---------------------------------------------------------------- migration 0007


@pytest.mark.db
@pytest.mark.unmigrated
async def test_migration_switches_every_scene_to_nes(fresh_db_settings: DatabaseSettings) -> None:
    await ensure_database(fresh_db_settings)
    engine = create_async_engine(fresh_db_settings.url())
    try:
        cfg = alembic_config()

        def upgrade_to(connection: Any, target: str) -> None:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, target)

        async with engine.begin() as conn:
            await conn.run_sync(upgrade_to, "0006")
            await conn.execute(text(
                "INSERT INTO scenes (slug, name, layout, settings) VALUES "
                "('a', 'A', '1v1', '{\"style\": \"modern\", \"lang\": \"en\"}'), "
                "('b', 'B', '1v1', '{}'), ('c', 'C', '4p', '{\"style\": \"nes\"}')"
            ))  # fmt: skip
        await migrate(engine)
        async with engine.connect() as conn:
            rows = dict((await conn.execute(text("SELECT slug, settings FROM scenes"))).all())
            audits = (await conn.execute(text(
                "SELECT entity_id, before->>'style' FROM audit_log WHERE actor = 'migration'"
            ))).all()  # fmt: skip
            width = await conn.scalar(text(
                "SELECT character_maximum_length FROM information_schema.columns "
                "WHERE table_name = 'scenes' AND column_name = 'layout'"
            ))  # fmt: skip
        assert {k: v["style"] for k, v in rows.items()} == {"a": "nes", "b": "nes", "c": "nes"}
        assert rows["a"]["lang"] == "en"  # everything else stays
        assert sorted(b for _, b in audits) == ["modern", "modern"]  # a and b changed, c not
        assert width == 64
    finally:
        await engine.dispose()


@pytest.mark.db
@pytest.mark.unmigrated
async def test_migration_0009_scene_flow(fresh_db_settings: DatabaseSettings) -> None:
    await ensure_database(fresh_db_settings)
    engine = create_async_engine(fresh_db_settings.url())
    cfg = alembic_config()

    def run(connection: Any, step: str, target: str) -> None:
        cfg.attributes["connection"] = connection
        (command.upgrade if step == "up" else command.downgrade)(cfg, target)

    try:
        async with engine.begin() as conn:
            await conn.run_sync(run, "up", "0008")
            await conn.execute(text(
                "INSERT INTO scenes (slug, name, layout, auto_round, qualifying) VALUES "
                "('q', 'Q', '1v1', false, true), ('r', 'R', '1v1', true, false), "
                "('p', 'P', '1v1', false, false)"
            ))  # fmt: skip
        async with engine.begin() as conn:
            await conn.run_sync(run, "up", "0009")
            flows = dict((await conn.execute(text("SELECT slug, flow FROM scenes"))).all())
            setting = await conn.scalar(
                text("SELECT value->>'next_round' FROM settings WHERE key = 'scenes.next_round'")
            )
        assert flows == {"q": "quali", "r": "phase", "p": "phase"}
        assert setting == "auto"  # scene r started its rounds automatically
        async with engine.begin() as conn:
            await conn.run_sync(run, "down", "0008")
            back = (await conn.execute(text(
                "SELECT slug, qualifying, auto_round FROM scenes ORDER BY slug"
            ))).all()  # fmt: skip
        assert [tuple(r) for r in back] == [
            ("p", False, True),
            ("q", True, True),
            ("r", False, True),
        ]
    finally:
        await engine.dispose()


# ---------------------------------------------------------------- API


@pytest.fixture
async def runtime(tmp_path: Path, fresh_db_settings: DatabaseSettings) -> AsyncIterator[Runtime]:
    rt = Runtime(
        load_settings(tmp_path / "none.toml", database=fresh_db_settings, data_dir=tmp_path)
    )
    await rt.db.run_bootstrap()
    async with rt.db.session() as s, s.begin():
        s.add_all([Station(id=f"st-{i}") for i in range(1, 5)])
    try:
        yield rt
    finally:
        await rt.updates.github.close()
        await rt.devices.close()
        await rt.db.dispose()


@pytest.fixture
async def client(runtime: Runtime) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=create_app(runtime), client=("192.168.1.50", 5000))
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://t",
        headers={"X-NestrisLTM-Shell-Token": runtime.shell_token},
    ) as c:
        yield c


@pytest.mark.db
async def test_scene_settings_api(runtime: Runtime, client: httpx.AsyncClient) -> None:
    r = await client.post("/api/scenes", json={"slug": "buehne", "name": "Bühne", "layout": "1v1_cam",
                                               "settings": {"camera_frames": True}})  # fmt: skip
    assert r.status_code == 201, r.text
    scene = r.json()
    assert scene["settings"]["style"] == "nes" and scene["settings"]["camera_frames"]
    bad = await client.post("/api/scenes", json={"slug": "x", "name": "X", "layout": "1v1",
                                                 "settings": {"script": "<b>"}})  # fmt: skip
    assert bad.status_code == 422
    assert (
        await client.post("/api/scenes", json={"slug": "y", "name": "Y", "layout": "custom:nope"})
    ).status_code == 422

    # The replay of a scene survives an edit of its look.
    async with runtime.db.session() as s, s.begin():
        await s.execute(
            text(
                "UPDATE scenes SET settings = settings || '{\"replay\": {\"game_id\": 7}}' WHERE slug = 'buehne'"
            )
        )
    r = await client.patch(f"/api/scenes/{scene['id']}", json={"settings": {"style": "modern"}})
    assert r.status_code == 200 and r.json()["settings"]["replay"] == {"game_id": 7}
    assert r.json()["settings"]["style"] == "modern"

    # Optimistic locking.
    stale = await client.patch(f"/api/scenes/{scene['id']}", json={"name": "Neu",
                                                                  "expected_updated_at": scene["updated_at"]})  # fmt: skip
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "stale"
    current = r.json()["updated_at"]
    ok = await client.patch(
        f"/api/scenes/{scene['id']}", json={"name": "Neu", "expected_updated_at": current}
    )
    assert ok.status_code == 200

    # Duplicate: new URL, same look and stations, no replay.
    await client.patch(
        f"/api/scenes/{scene['id']}", json={"slots": [{"slot": 0, "station_id": "st-1"}]}
    )
    dup = await client.post(f"/api/scenes/{scene['id']}/duplicate", json={})
    assert dup.status_code == 201
    d = dup.json()
    assert d["slug"] == "buehne-kopie" and d["name"] == "Neu (Kopie)"
    assert d["settings"]["style"] == "modern" and "replay" not in d["settings"]
    assert d["slots"][0]["station_id"] == "st-1"
    assert (await client.post(f"/api/scenes/{scene['id']}/duplicate", json={})).json()[
        "slug"
    ] == "buehne-kopie-2"


@pytest.mark.db
async def test_layout_api(runtime: Runtime, client: httpx.AsyncClient) -> None:
    r = await client.post("/api/overlay-layouts", json={"name": "Mein 1v1", "definition": VALID})
    assert r.status_code == 201, r.text
    layout = r.json()
    key, lid = layout["key"], layout["id"]
    assert key == f"custom:{lid}" and layout["version"] == 1 and layout["slots"] == 2

    bad = _broken(lambda d: d["elements"][1].update(slot=7))
    r = await client.post("/api/overlay-layouts", json={"name": "x", "definition": bad})
    assert r.status_code == 422 and r.json()["detail"]["errors"][0]["element"] is not None

    templates = (await client.get("/api/studio/templates")).json()
    assert {t["id"] for t in templates} >= {"1v1_cam", "2x1v1_cam"}
    r = await client.post(
        "/api/overlay-layouts", json={"name": "T", "definition": templates[0]["definition"]}
    )
    assert r.status_code == 201, r.text
    await client.delete(f"/api/overlay-layouts/{r.json()['id']}")

    # Listed next to the built-in layouts; usable by a scene; public for the overlay.
    layouts = (await client.get("/api/scenes/layouts")).json()
    assert any(item["id"] == key and item["custom"] for item in layouts)
    r = await client.post("/api/scenes", json={"slug": "eigen", "name": "Eigen", "layout": key,
                                               "slots": [{"slot": i, "station_id": f"st-{i + 1}"} for i in range(4)]})  # fmt: skip
    assert r.status_code == 201
    assert len(r.json()["slots"]) == 2  # the layout has two slots
    await runtime.scenes.load()
    state = runtime.scenes.compute_state(runtime.scenes.scenes["eigen"])
    assert state["scene"]["layout"] == key and state["scene"]["layout_rev"] == f"{lid}:1"
    assert state["scene"]["pairs"] == [[0, 1]] and [g["group"] for g in state["groups"]] == [0]
    async with httpx.AsyncClient(
        transport=client._transport, base_url="http://t"
    ) as public:  # no admin
        assert (await public.get(f"/api/overlay-layouts/{lid}")).status_code == 200
        assert (await public.get("/api/overlay-layouts")).status_code == 401

    # Saving: optimistic locking, then a new revision for the overlays.
    changed = copy.deepcopy(VALID)
    changed["elements"][1]["x"] = 620
    r = await client.put(
        f"/api/overlay-layouts/{lid}", json={"expected_version": 1, "definition": changed}
    )
    assert r.status_code == 200 and r.json()["version"] == 2
    stale = await client.put(
        f"/api/overlay-layouts/{lid}", json={"expected_version": 1, "name": "x"}
    )
    assert stale.status_code == 409 and stale.json()["detail"]["version"] == 2
    assert (
        runtime.scenes.compute_state(runtime.scenes.scenes["eigen"])["scene"]["layout_rev"]
        == f"{lid}:2"
    )
    # Fewer slots than a scene uses: refused.
    one = {**VALID, "slots": 1, "pairs": [], "elements": [VALID["elements"][0]]}
    r = await client.put(
        f"/api/overlay-layouts/{lid}", json={"expected_version": 2, "definition": one}
    )
    assert r.status_code == 409

    # Duplicate, and no delete while a scene uses it.
    dup = await client.post(f"/api/overlay-layouts/{lid}/duplicate", json={})
    assert dup.status_code == 201 and dup.json()["name"] == "Mein 1v1 (Kopie)"
    r = await client.delete(f"/api/overlay-layouts/{lid}")
    assert r.status_code == 409 and r.json()["detail"]["scenes"] == ["eigen"]
    assert (await client.delete(f"/api/overlay-layouts/{dup.json()['id']}")).status_code == 200
    listing = (await client.get("/api/overlay-layouts")).json()
    assert [x["used_by"] for x in listing] == [["eigen"]]


# ---------------------------------------------------------------- export / import


async def _import(client: httpx.AsyncClient, file: dict[str, Any], **kw: Any) -> httpx.Response:
    return await client.post("/api/studio/import", json={"file": file, **kw})


@pytest.mark.db
async def test_export_import_round_trip(runtime: Runtime, client: httpx.AsyncClient) -> None:
    lay = (
        await client.post("/api/overlay-layouts", json={"name": "Eigen", "definition": VALID})
    ).json()
    a = (await client.post("/api/scenes", json={
        "slug": "buehne", "name": "Bühne", "layout": lay["key"], "flow": "quali",
        "settings": {"style": "nes", "theme": {"accent": "#ff00ff"}},
        "slots": [{"slot": 0, "station_id": "st-1", "name_override": "Erv"}],
    })).json()  # fmt: skip
    b = (
        await client.post(
            "/api/scenes", json={"slug": "vier", "name": "Vier", "layout": "2x1v1_cam"}
        )
    ).json()
    async with runtime.db.session() as s, s.begin():
        await s.execute(
            text(
                "UPDATE scenes SET settings = settings || '{\"replay\": {\"game_id\": 1}}' WHERE slug = 'buehne'"
            )
        )

    r = await client.get(f"/api/studio/export?scenes={a['id']}")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    file = r.json()
    assert file["format"] == "nestrisltm/scenes" and [s["slug"] for s in file["scenes"]] == [
        "buehne"
    ]
    assert [x["id"] for x in file["layouts"]] == [lay["id"]]  # its own layout travels along
    scene = file["scenes"][0]
    assert "replay" not in scene["settings"] and "slots" not in scene  # only the look
    assert scene["settings"]["theme"] == {"accent": "#ff00ff"}
    assert "flow" not in scene and "mode" not in scene  # how it runs stays local
    everything = (await client.get("/api/studio/export")).json()
    assert {s["slug"] for s in everything["scenes"]} == {"buehne", "vier"}

    # Into an empty installation: everything new, the layout keeps its id.
    await client.delete(f"/api/scenes/{a['id']}")
    await client.delete(f"/api/scenes/{b['id']}")
    await client.delete(f"/api/overlay-layouts/{lay['id']}")
    dry = (await _import(client, file)).json()
    assert (
        dry["ok"] and dry["scenes"][0]["status"] == "new" and dry["layouts"][0]["status"] == "new"
    )
    assert (await client.get("/api/scenes")).json() == []  # a dry run changes nothing
    done = await _import(client, file, dry_run=False)
    assert done.status_code == 200, done.text
    scenes = (await client.get("/api/scenes")).json()
    assert [(s["slug"], s["layout"]) for s in scenes] == [("buehne", lay["key"])]
    assert scenes[0]["slots"] == [] and scenes[0]["settings"]["theme"] == {"accent": "#ff00ff"}
    assert scenes[0]["flow"] == "phase"  # imported scenes follow the tournament phase
    # A file of 0.2.x (mode / auto_round / qualifying): imports, those are ignored.
    old = {**file, "scenes": [file["scenes"][0] | {"slug": "alt", "mode": "worst_out",
                                                    "auto_round": True, "qualifying": True}]}  # fmt: skip
    assert (await _import(client, old, dry_run=False)).status_code == 200
    alt = next(s for s in (await client.get("/api/scenes")).json() if s["slug"] == "alt")
    assert alt["flow"] == "phase" and alt["mode"] == "none"
    await client.delete(f"/api/scenes/{alt['id']}")

    # Again: the scene is in conflict (default: a renamed copy), the layout identical.
    dry = (await _import(client, file)).json()
    assert (
        dry["scenes"][0]["status"] == "conflict"
        and dry["scenes"][0]["suggested_slug"] == "buehne-2"
    )
    assert dry["layouts"][0]["status"] == "same"
    await _import(client, file, dry_run=False)
    assert sorted(s["slug"] for s in (await client.get("/api/scenes")).json()) == [
        "buehne",
        "buehne-2",
    ]
    assert len((await client.get("/api/overlay-layouts")).json()) == 1

    # Overwrite keeps the stations of the existing scene.
    target = next(s for s in (await client.get("/api/scenes")).json() if s["slug"] == "buehne")
    await client.patch(f"/api/scenes/{target['id']}", json={"settings": {"style": "modern"},
                                                            "slots": [{"slot": 0, "station_id": "st-2"}]})  # fmt: skip
    await _import(
        client, file, dry_run=False, scenes={"buehne": "overwrite"}, layouts={lay["id"]: "keep"}
    )
    target = next(s for s in (await client.get("/api/scenes")).json() if s["slug"] == "buehne")
    assert target["settings"]["style"] == "nes" and target["slots"][0]["station_id"] == "st-2"


@pytest.mark.db
async def test_import_conflicts_and_errors(runtime: Runtime, client: httpx.AsyncClient) -> None:
    lay = (
        await client.post("/api/overlay-layouts", json={"name": "Eigen", "definition": VALID})
    ).json()
    await client.post("/api/scenes", json={"slug": "eigen", "name": "Eigen", "layout": lay["key"]})
    file = (await client.get("/api/studio/export")).json()

    # The local layout changed meanwhile: conflict. "copy" adds a new layout and
    # the imported scene uses the copy.
    changed = copy.deepcopy(VALID)
    changed["elements"][1]["x"] = 700
    await client.put(
        f"/api/overlay-layouts/{lay['id']}", json={"expected_version": 1, "definition": changed}
    )
    dry = (await _import(client, file)).json()
    assert dry["layouts"][0]["status"] == "conflict"
    r = await _import(client, file, dry_run=False, layouts={lay["id"]: "copy"})
    assert r.status_code == 200, r.text
    layouts = {x["name"]: x for x in (await client.get("/api/overlay-layouts")).json()}
    assert set(layouts) == {"Eigen", "Eigen (Import)"}
    copy_key = layouts["Eigen (Import)"]["key"]
    assert {s["slug"]: s["layout"] for s in (await client.get("/api/scenes")).json()}[
        "eigen-2"
    ] == copy_key
    # "replace" overwrites the local layout instead.
    r = await _import(
        client, file, dry_run=False, scenes={"eigen": "skip"}, layouts={lay["id"]: "replace"}
    )
    assert r.status_code == 200
    replaced = (await client.get(f"/api/overlay-layouts/{lay['id']}")).json()
    assert (
        replaced["definition"]["elements"][1]["x"] == VALID["elements"][1]["x"]
        and replaced["version"] == 3
    )

    # Not allowed for the status: refused, nothing changes.
    before = len((await client.get("/api/scenes")).json())
    r = await _import(client, file, dry_run=False, scenes={"eigen": "create"})
    assert r.status_code == 409
    assert len((await client.get("/api/scenes")).json()) == before

    # Broken files.
    assert (await _import(client, {"format": "other"})).status_code == 422
    assert (await _import(client, {**file, "version": 9})).status_code == 422
    bad = copy.deepcopy(file)
    bad["scenes"][0]["settings"] = {"style": "neon"}
    bad["layouts"][0]["definition"]["elements"][0]["slot"] = 7
    dry = (await _import(client, bad)).json()
    assert not dry["ok"] and dry["scenes"][0]["errors"] and dry["layouts"][0]["errors"]
    r = await _import(client, bad, dry_run=False)
    assert r.status_code == 409 and len((await client.get("/api/scenes")).json()) == before
    huge = {**file, "layouts": [], "scenes": [{**file["scenes"][0], "name": "x" * 100}] * 20000}
    assert (await _import(client, huge)).status_code in (413, 422)
    missing = copy.deepcopy(file)
    missing["layouts"] = []
    missing["scenes"][0]["layout"] = "custom:00000000-0000-4000-8000-000000000000"
    assert "neither built in" in (await _import(client, missing)).json()["scenes"][0]["errors"][0]


# ---------------------------------------------------------------- templates, adapt, reset


def test_every_main_builtin_layout_has_a_template() -> None:
    for builtin in ("single", "single_compact", "1v1", "1v1_cam", "2x1v1", "2x1v1_cam", "4p"):
        template = layout_templates.BY_BUILTIN[builtin]
        assert ol.parse(template.definition()).slots == LAYOUTS[builtin].slots
        pairs = [tuple(p) for p in template.definition()["pairs"]]
        assert pairs == [tuple(p) for p in LAYOUTS[builtin].pairs]
    featured = {t.id for t in layout_templates.TEMPLATES if t.featured}
    assert featured == {
        "2x1v1_cam", "4p_quad", "1v1", "1v1_arena", "1v1_wm", "single",
        "player_duel_left", "player_duel_right",
    }  # fmt: skip
    # Everyone against everyone: no pairs, so the round modes apply.
    quad = ol.parse(layout_templates.BY_ID["4p_quad"].definition())
    assert quad.slots == 4 and not quad.pairs
    assert ol.to_layout("x", "x", "", quad).supports_modes


def test_player_views_come_as_mirrored_pairs() -> None:
    views = [t for t in layout_templates.TEMPLATES if t.perspective == "player"]
    assert len(views) == 8
    for left in (t for t in views if t.side == "left"):
        right = layout_templates.BY_ID[layout_templates.for_side(left.id, "right")]
        a, b = left.definition()["elements"], right.definition()["elements"]
        assert [e["id"] for e in a] == [e["id"] for e in b]
        assert all(x["x"] + x["w"] == ol.CANVAS_W - y["x"] for x, y in zip(a, b, strict=True))
        # The opponent is there: name, station, hearts, score.
        kinds = {(e["type"], e.get("props", {}).get("show")) for e in a if e.get("slot") == 1}
        assert {("name", None), ("name", "station"), ("hearts", None), ("stat", None)} <= kinds


def test_apply_show_hides_switched_off_blocks() -> None:
    definition = layout_templates.apply_show(
        layout_templates.one_vs_one(), {"pace": False, "header": False, "next": True}
    )
    hidden = {e["id"] for e in definition["elements"] if e.get("hidden")}
    assert hidden == {"pace-s0", "pace-s1", "title", "round"}
    ol.parse(definition)  # still valid


@pytest.mark.db
async def test_adapt_reset_and_scene_from_template(
    runtime: Runtime, client: httpx.AsyncClient
) -> None:
    # A scene with a built-in layout becomes editable: its own layout from the template.
    r = await client.post("/api/scenes", json={"slug": "duell", "name": "Duell", "layout": "1v1",
                                               "settings": {"show": {"pace": False}}})  # fmt: skip
    assert r.status_code == 201, r.text
    scene_id = r.json()["id"]
    r = await client.post(f"/api/scenes/{scene_id}/edit-layout", json={})
    assert r.status_code == 200, r.text
    own = r.json()["layout"]
    assert own["template_id"] == "1v1" and own["name"] == "Duell" and own["slots"] == 2
    assert r.json()["scene"]["layout"] == own["key"]
    hidden = {e["id"] for e in own["definition"]["elements"] if e.get("hidden")}
    assert hidden == {"pace-s0", "pace-s1"}
    # Asking again changes nothing; "copy" gives the scene a copy of its own.
    again = await client.post(f"/api/scenes/{scene_id}/edit-layout", json={})
    assert again.json()["layout"]["id"] == own["id"]
    copied = await client.post(f"/api/scenes/{scene_id}/edit-layout", json={"copy": True})
    assert copied.json()["layout"]["id"] != own["id"]
    assert copied.json()["layout"]["template_id"] == "1v1"
    own = copied.json()["layout"]

    # Reset: back to the template (pace shows again), a normal versioned save.
    moved = copy.deepcopy(own["definition"])
    moved["elements"][0]["x"] += 40
    r = await client.put(f"/api/overlay-layouts/{own['id']}",
                         json={"expected_version": 1, "definition": moved})  # fmt: skip
    assert r.status_code == 200
    stale = await client.post(
        f"/api/overlay-layouts/{own['id']}/reset", json={"expected_version": 1}
    )
    assert stale.status_code == 409
    r = await client.post(f"/api/overlay-layouts/{own['id']}/reset", json={"expected_version": 2})
    assert r.status_code == 200 and r.json()["version"] == 3
    assert r.json()["definition"] == ol.parse(layout_templates.BY_ID["1v1"].definition()).dump()

    # A layout without a template cannot be reset; replay cannot be adapted.
    plain = await client.post("/api/overlay-layouts", json={"name": "P", "definition": VALID})
    r = await client.post(f"/api/overlay-layouts/{plain.json()['id']}/reset",
                          json={"expected_version": 1})  # fmt: skip
    assert r.status_code == 409 and r.json()["detail"]["code"] == "no_template"
    r = await client.post("/api/scenes", json={"slug": "rp", "name": "RP", "layout": "replay"})
    r = await client.post(f"/api/scenes/{r.json()['id']}/edit-layout", json={})
    assert r.status_code == 409

    # New scene straight from a template; its duplicate gets its own layout copy.
    r = await client.post(
        "/api/scenes", json={"slug": "vier", "name": "Vier", "template": "4p_quad"}
    )
    assert r.status_code == 201, r.text
    vier = r.json()
    assert vier["layout"].startswith("custom:")
    dup = (await client.post(f"/api/scenes/{vier['id']}/duplicate", json={})).json()
    assert dup["layout"].startswith("custom:") and dup["layout"] != vier["layout"]
    bad = await client.post("/api/scenes", json={"slug": "z", "name": "Z", "template": "nope"})
    assert bad.status_code == 422
    both = await client.post("/api/scenes", json={"slug": "z", "name": "Z", "layout": "1v1",
                                                  "template": "1v1"})  # fmt: skip
    assert both.status_code == 422


def test_links_are_optional_checked_and_dumped_lean() -> None:
    data = copy.deepcopy(VALID)
    assert "links" not in ol.parse(data).dump()
    data["links"] = [{"from": 0, "to": 1, "flip_x": True}]
    assert ol.parse(data).dump()["links"] == [{"from": 0, "to": 1, "flip_x": True}]
    for bad, message in (
        ([{"from": 0, "to": 0}], "not possible"),
        ([{"from": 0, "to": 5}], "not possible"),
        ([{"from": 0, "to": 1}, {"from": 0, "to": 1, "dy": 8}], "two masters"),
        ([{"from": 0, "to": 1, "pair": True}], "not possible"),  # only one pair
        ([{"from": 0, "to": 1, "glow": True}], "glow"),
    ):
        data["links"] = bad
        with pytest.raises(ValueError, match=message):
            ol.parse(data)


# ---------------------------------------------------------------- pictures

PNG = b"\x89PNG\r\n\x1a\n" + b"one"
GIF = b"GIF89a" + b"two"


def _with_image(image_id: str, **element: Any) -> dict[str, Any]:
    definition = copy.deepcopy(VALID)
    definition["elements"].append(
        {"id": "pic-1", "type": "image", "x": 0, "y": 0, "w": 100, "h": 50,
         "props": {"image": image_id}, **element}
    )  # fmt: skip
    return definition


def test_image_element_and_layer_names() -> None:
    plain = ol.parse(_with_image("a" * 64)).dump()["elements"][-1]
    assert plain["props"] == {"image": "a" * 64}
    assert "name" not in plain  # older definitions stay as they are
    assert ol.parse(_with_image("a" * 64, name="Logo")).dump()["elements"][-1]["name"] == "Logo"
    assert images.used_images(_with_image("a" * 64)) == {"a" * 64}
    for props in ({}, {"image": "../x"}, {"image": "a" * 64, "opacity": 101}):
        with pytest.raises(ValueError):
            ol.parse(_with_image("a" * 64, props=props))


def test_tug_of_war_colours_are_optional_and_checked() -> None:
    def bar(**props: Any) -> dict[str, Any]:
        definition = copy.deepcopy(VALID)
        definition["elements"] = [
            {"id": "b", "type": "lead_bar", "pair": 0, "x": 0, "y": 0, "w": 300, "h": 40,
             "props": props}
        ]  # fmt: skip
        return ol.parse(definition).dump()["elements"][0]["props"]

    assert bar() == {}
    own = {"color_mode": "good_neutral", "color_lead": "#00ff00"}
    assert bar(**own) == own
    for bad in ({"color_mode": "rainbow"}, {"color_behind": "red"}):
        with pytest.raises(ValueError):
            bar(**bad)


def test_image_types_and_names() -> None:
    assert images.image_type(PNG) == "png" and images.image_type(GIF) == "gif"
    assert images.image_type(b"<svg onload=alert(1)>") is None
    assert images.clean_name("C:\\x\\Logo\n.png") == "Logo.png"
    assert images.clean_name("  ") == "image"


@pytest.mark.db
async def test_images_api(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    up = await client.post("/api/studio/images?name=Logo.png", content=PNG)
    assert up.status_code == 201, up.text
    iid = up.json()["id"]
    again = await client.post("/api/studio/images?name=Other.png", content=PNG)
    assert again.json()["id"] == iid and again.json()["name"] == "Logo.png"  # stored once
    bad = await client.post("/api/studio/images?name=x.svg", content=b"<svg/>")
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "bad_type"
    monkeypatch.setattr(images, "MAX_IMAGE_BYTES", 20)
    big = await client.post("/api/studio/images", content=PNG + b"x" * 20)
    assert big.status_code == 413 and big.json()["detail"]["code"] == "too_large"
    monkeypatch.setattr(images, "MAX_IMAGES", 1)
    more = await client.post("/api/studio/images", content=GIF)
    assert more.status_code == 422 and more.json()["detail"]["code"] == "too_many"

    # Public, without a login.
    shown = await client.get(f"/overlay-images/{iid}", headers={"X-NestrisLTM-Shell-Token": ""})
    assert shown.content == PNG and shown.headers["content-type"] == "image/png"
    assert shown.headers["x-content-type-options"] == "nosniff"
    assert "immutable" in shown.headers["cache-control"]
    for unknown in ("0" * 64, "nope"):
        assert (await client.get(f"/overlay-images/{unknown}")).status_code == 404
    for call in (client.get("/api/studio/images", headers={"X-NestrisLTM-Shell-Token": ""}),
                 client.post("/api/studio/images", content=GIF,
                             headers={"X-NestrisLTM-Shell-Token": ""})):  # fmt: skip
        assert (await call).status_code == 401

    lay = (await client.post("/api/overlay-layouts", json={
        "name": "Mit Bild", "definition": _with_image(iid)})).json()  # fmt: skip
    listed = (await client.get("/api/studio/images")).json()
    assert [(i["id"], i["used_by"]) for i in listed] == [(iid, ["Mit Bild"])]
    used = await client.delete(f"/api/studio/images/{iid}")
    assert used.status_code == 409 and used.json()["detail"]["code"] == "in_use"
    await client.delete(f"/api/overlay-layouts/{lay['id']}")
    assert (await client.delete(f"/api/studio/images/{iid}")).status_code == 204
    assert (await client.delete(f"/api/studio/images/{iid}")).status_code == 404


@pytest.mark.db
async def test_images_travel_with_an_export(client: httpx.AsyncClient) -> None:
    iid = (await client.post("/api/studio/images?name=Logo.png", content=PNG)).json()["id"]
    await client.post("/api/studio/images?name=unused.gif", content=GIF)
    lay = (await client.post("/api/overlay-layouts", json={
        "name": "Mit Bild", "definition": _with_image(iid)})).json()  # fmt: skip
    file = (await client.get(f"/api/studio/export?layouts={lay['id']}")).json()
    assert [(i["id"], i["name"]) for i in file["images"]] == [(iid, "Logo.png")]

    await client.delete(f"/api/overlay-layouts/{lay['id']}")
    await client.delete(f"/api/studio/images/{iid}")
    # Damaged or passed off as another picture: refused as a whole.
    for data in ("%%%", base64.b64encode(GIF).decode(), base64.b64encode(b"<svg/>").decode()):
        broken = {**file, "images": [{**file["images"][0], "data": data}]}
        assert (await _import(client, broken)).status_code == 422
    # A skipped layout brings no pictures along.
    skip = await _import(client, file, dry_run=False, layouts={lay["id"]: "skip"})
    assert skip.status_code == 200
    assert (await client.get(f"/overlay-images/{iid}")).status_code == 404
    done = await _import(client, file, dry_run=False)
    assert done.status_code == 200, done.text
    assert (await client.get(f"/overlay-images/{iid}")).content == PNG
