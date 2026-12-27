"""The control room, by station: who plays where against whom, which matches are left.

Everything is derived from the live hub (cards and games), the bracket with
its hearts and the scenes. Showing and switching scenes is OBS's job; the
control room only needs scenes to find the round behind a pair of stations
(``targets``): one button moves every main scene that shows this pair.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nestris_ltm.core.bracket import Bracket, Match, MatchKind
from nestris_ltm.db.models import EventHiddenStation, Station
from nestris_ltm.live.hub import StationState
from nestris_ltm.services import events
from nestris_ltm.services.match_lives import all_matches, round_name
from nestris_ltm.services.scenes import SceneRuntime

if TYPE_CHECKING:
    from nestris_ltm.runtime import Runtime

# Match states in the order the control room lists them.
ORDER = ("running", "ready", "missing", "open", "waiting", "done")


@dataclass(frozen=True)
class Target:
    """A pair of a main scene that shows a station."""

    scene: SceneRuntime
    group: int
    slot: int  # the station's
    partner: str | None  # the station it plays against


def _pair_targets(rt: Runtime, station_id: str) -> list[Target]:
    out = []
    for scene in sorted(rt.scenes.scenes.values(), key=lambda s: s.id):
        if scene.source is not None or scene.qualifying:
            continue
        for group, pair in enumerate(scene.layout.pairs):
            for slot, other in (pair, pair[::-1]):
                cfg, vs = scene.slots.get(slot), scene.slots.get(other)
                if cfg is not None and cfg.station_id == station_id:
                    out.append(Target(scene, group, slot, vs.station_id if vs else None))
    return out


def targets(rt: Runtime, station_id: str, opponent: str | None = None) -> list[Target]:
    """Every scene pair showing the station against ``opponent`` (None: against
    the station it faces in the first scene)."""
    found = _pair_targets(rt, station_id)
    if opponent is None and found:
        opponent = next((t.partner for t in found if t.partner), None)
    return [t for t in found if t.partner == opponent]


def _playing(station: StationState, now: datetime) -> bool:
    live = station.live
    return (
        live is not None
        and station.online(now)
        and not live.demo
        and live.game_state in ("in_game", "paused")
    )


def _match_for(
    rt: Runtime, station: StationState, target: Target | None
) -> tuple[dict[str, Any] | None, int | None]:
    """(match, player id) of a station: a match put there by hand, else the
    match of the player whose card is on it, else the one the scene shows."""
    info = rt.lives.pair_info(target.scene, target.group) if target else None
    bound = (info, info["slots"][target.slot]["player_id"]) if info and target else None
    if bound and bound[0]["bound_by"] == "manual" and bound[0]["winner_id"] is None:
        return rt.lives.match_view(bound[0]["match_id"]), bound[1]
    if station.player_id is not None:
        return rt.lives.player_match(station.player_id), station.player_id
    if bound:
        return rt.lives.match_view(bound[0]["match_id"]), bound[1]
    return None, None


def _station_view(
    rt: Runtime, station: StationState, names: dict[str, str], now: datetime
) -> dict[str, Any]:
    seeded = rt.tournament.state.is_seeded
    target = next(iter(targets(rt, station.id)), None)
    match, player_id = _match_for(rt, station, target) if seeded else (None, None)
    me = other = None
    if match is not None:
        me = next((p for p in match["players"] if p["id"] == player_id), None)
        other = next((p for p in match["players"] if p["id"] != player_id), None)

    partner = target.partner if target else None
    at = None
    if other is not None:
        at = next((s.id for s in rt.hub.stations() if s.player_id == other["id"]), None)
        # Nobody checked in there yet: the station the scene puts them at.
        if at is None and partner and rt.hub.station(partner).player_id is None:
            at = partner

    round_targets = targets(rt, station.id, at) if at else targets(rt, station.id)
    reason = None
    if not seeded:
        reason = "quali"
    elif not round_targets:
        reason = "other_station" if _pair_targets(rt, station.id) else "no_scene"
    winner = match["winner_id"] if match else None
    return {
        "id": station.id,
        "name": names.get(station.id, station.id),
        "online": station.online(now),
        "stale": station.stale(now),
        "card_present": bool(station.player and station.player.present),
        "playing": _playing(station, now),
        "game_external_id": station.live.game_id if station.live else None,
        "player": {
            "id": me["id"] if me else station.player_id,
            "name": me["nickname"] if me else station.player_nickname,
        }
        if me or station.player_nickname
        else None,
        "card_named": station.player_source == "card",
        # The player was put there by hand, there is no card.
        "manual_player": station.player_source == "manual",
        # Somebody else's card is on the station of a match put there by hand.
        "other_card": station.player_nickname
        if me and station.player_id is not None and station.player_id != me["id"]
        else None,
        "opponent": {"id": other["id"], "name": other["nickname"], "station_id": at,
                     "station_name": names.get(at, at) if at else None}
        if other
        else None,
        "partner_station_id": at or partner,
        "match": {
            "match_id": match["match_id"],
            "round_name": match["round_name"],
            "lives": me["lives"],
            "max_lives": match["max_lives"],
            "result": None if winner is None else "won" if winner == me["id"] else "lost",
        }
        if match and me
        else None,
        "manual_match": _manual(rt, round_targets),
        "scenes": [t.scene.name for t in round_targets],
        "round": round_targets[0].scene.group_round(round_targets[0].group).number
        if round_targets
        else None,
        "round_blocked": reason,
    }  # fmt: skip


def _manual(rt: Runtime, found: list[Target]) -> str | None:
    for t in found:
        binding = rt.lives.binding(t.scene.id, t.group)
        if binding is not None and binding.bound_by == "manual":
            return binding.match_id
    return None


def _waits_for(bracket: Bracket, match: Match) -> list[dict[str, Any]]:
    """The undecided matches whose winner (or loser) comes into this one."""
    if match.match_id == bracket.third_place_match.match_id:
        feeders, take = (bracket.rounds[-2].matches if len(bracket.rounds) > 1 else []), "loser"
    elif match.round < 2:
        return []
    else:
        before = bracket.rounds[match.round - 2].matches
        feeders, take = before[2 * match.match_index : 2 * match.match_index + 2], "winner"
    return [
        {"take": take, "round_name": round_name(bracket, m), "number": m.match_index + 1}
        for m in feeders
        if m.kind in (MatchKind.REAL, MatchKind.PENDING) and m.effective_winner is None
    ]


def _match_rows(rt: Runtime, stations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every match of the bracket with who is already at a station."""
    state = rt.tournament.state
    if not state.is_seeded:
        return []
    bracket = state.bracket()
    # From the station cards, so a match put on stations by hand counts too.
    by_player = {s["player"]["id"]: s for s in stations if s["player"]}
    rows = []
    for match in all_matches(bracket):
        if match.hidden or match.kind not in (MatchKind.REAL, MatchKind.PENDING):
            continue
        view = rt.lives.view(match, bracket)
        players = []
        for p in view["players"]:
            at = by_player.get(p["id"])
            players.append(
                {
                    **p,
                    "station_id": at["id"] if at else None,
                    "station_name": at["name"] if at else None,
                }
            )
        here = [by_player[p["id"]] for p in players if p["station_id"]]
        if view["winner_id"] is not None:
            status = "done"
        elif match.kind == MatchKind.PENDING:
            status = "waiting"
        elif len(here) == 2:
            started = any(not e["undone"] for e in view["events"])
            status = "running" if started or any(s["playing"] for s in here) else "ready"
        else:
            status = "missing" if here else "open"
        rows.append(
            {
                "match_id": match.match_id,
                "round": match.round,
                "round_name": view["round_name"],
                "number": match.match_index + 1,
                "status": status,
                "players": players,
                "max_lives": view["max_lives"],
                "winner_id": view["winner_id"],
                "waits_for": _waits_for(bracket, match) if status == "waiting" else [],
            }
        )
    # The third-place match (round 0) is played right before the final.
    last = len(bracket.rounds)
    rows.sort(key=lambda r: (ORDER.index(r["status"]), r["round"] or last - 0.5, r["number"]))
    return rows


async def overview(rt: Runtime, session: AsyncSession) -> dict[str, Any]:
    now = datetime.now(UTC)
    event = await events.active_event(session)
    hidden: set[str] = set()
    if event is not None:
        hidden = set(
            await session.scalars(
                select(EventHiddenStation.station_id).where(EventHiddenStation.event_id == event.id)
            )
        )
    rows = await session.execute(select(Station.id, Station.name))
    names = {row.id: row.name for row in rows if row.name}
    # Only stations that ever reported: ``hub.station(id)`` also creates empty ones.
    stations = sorted(
        (s for s in rt.hub.stations() if s.status is not None and s.id not in hidden),
        key=lambda s: s.id,
    )
    for s in stations:
        assert s.status is not None
        names[s.id] = s.status.name or names.get(s.id) or s.id
    views = [_station_view(rt, s, names, now) for s in stations]
    matches = _match_rows(rt, views)
    return {
        "seeded": rt.tournament.state.is_seeded,
        "stations": views,
        "matches": matches,
        "progress": {
            "done": sum(m["status"] == "done" for m in matches),
            "total": len(matches),
        },
    }
