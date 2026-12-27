"""The control room (admin UI "Regie"): stations, matches and rounds by station.

The caller only knows stations; which scenes show them is looked up here
(``services/regie.py``), and every one of them moves on together.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field, model_validator

from nestris_ltm.api.auth import CrewDep
from nestris_ltm.api.deps import SessionDep, get_runtime
from nestris_ltm.services import audit, regie
from nestris_ltm.services.players import normalize_nickname
from nestris_ltm.services.regie import Target
from nestris_ltm.services.station_players import AssignError
from nestris_ltm.services.tournament import NoActiveEventError

router = APIRouter(prefix="/api/regie", tags=["regie"])


class PairIn(BaseModel):
    """The station it plays against (as shown on the card); None: any."""

    opponent_station_id: str | None = Field(default=None, max_length=64)


class MatchIn(PairIn):
    # None: back to the automatic assignment.
    match_id: str | None = Field(default=None, max_length=16)


class PlayerAtStationIn(BaseModel):
    """A known player, or the name of one (created if there is none yet)."""

    player_id: int | None = None
    nickname: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _one(self) -> PlayerAtStationIn:
        self.nickname = normalize_nickname(self.nickname) if self.nickname else None
        if (self.player_id is None) == (not self.nickname):
            raise ValueError("either player_id or nickname")
        return self


@router.get("")
async def overview(request: Request, _: CrewDep, session: SessionDep) -> dict[str, Any]:
    return await regie.overview(get_runtime(request), session)


def _targets(request: Request, station_id: str, body: PairIn) -> list[Target]:
    found = regie.targets(get_runtime(request), station_id, body.opponent_station_id)
    if not found:
        raise HTTPException(status.HTTP_409_CONFLICT, "no scene shows these stations as a pair")
    return found


async def _audit(
    session: SessionDep, actor: str, action: str, station_id: str, found: list[Target], **more: Any
) -> None:
    async with session.begin():
        await audit.record(
            session, actor=actor, action=action, entity="station", entity_id=station_id,
            after={"scenes": [t.scene.slug for t in found], **more},
        )  # fmt: skip


@router.post("/stations/{station_id}/round")
async def new_round(
    station_id: str, body: PairIn, request: Request, p: CrewDep, session: SessionDep
) -> dict[str, Any]:
    """Next round for this station and its opponent, in every scene that shows them."""
    found = _targets(request, station_id, body)
    engine = get_runtime(request).scenes
    numbers = [(await engine.new_round(t.scene.slug, t.group))[t.group] for t in found]
    await _audit(session, p.actor, "round", station_id, found, round=max(numbers))
    return {"ok": True, "round": max(numbers), "scenes": [t.scene.slug for t in found]}


@router.post("/stations/{station_id}/reset")
async def reset(
    station_id: str, body: PairIn, request: Request, p: CrewDep, session: SessionDep
) -> dict[str, Any]:
    """Let the station play again in the current round (a wrong or aborted game)."""
    found = _targets(request, station_id, body)
    for t in found:
        await get_runtime(request).scenes.reset_slot(t.scene.slug, t.slot)
    await _audit(session, p.actor, "reset_slot", station_id, found)
    return {"ok": True, "scenes": [t.scene.slug for t in found]}


@router.put("/stations/{station_id}/match")
async def put_match(station_id: str, body: MatchIn, request: Request, p: CrewDep) -> dict[str, Any]:
    """Put a match on this pair of stations by hand."""
    found = _targets(request, station_id, body)
    try:
        for t in found:
            await get_runtime(request).lives.bind(t.scene.id, t.group, body.match_id, p.actor)
    except (ValueError, NoActiveEventError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"ok": True, "scenes": [t.scene.slug for t in found]}


@router.put("/stations/{station_id}/player")
async def put_player(
    station_id: str, body: PlayerAtStationIn, request: Request, p: CrewDep, _: SessionDep
) -> dict[str, Any]:
    """Put a player on a station without a card; a card replaces them."""
    try:
        player = await get_runtime(request).station_players.assign(
            station_id, player_id=body.player_id, nickname=body.nickname, actor=p.actor
        )
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except AssignError as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, {"code": exc.code, "message": str(exc)}
        ) from exc
    return {"ok": True, "player": player}


@router.delete("/stations/{station_id}/player")
async def clear_player(
    station_id: str, request: Request, p: CrewDep, _: SessionDep
) -> dict[str, Any]:
    runtime = get_runtime(request)
    cleared = await runtime.station_players.clear(station_id, actor=p.actor)
    if cleared:
        runtime.scenes.forget_player(station_id)
    return {"ok": True, "cleared": cleared}
