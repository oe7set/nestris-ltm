"""Game writes coming from the station ingest.

Every write is idempotent: MQTT delivery is at-least-once and events can
arrive out of order (a spooled ``game_end`` may come before ``game_start``),
so all writes are upserts keyed on the station's ``game_id``
(``games.external_id``). Games edited by the crew (``is_edited``) are never
overwritten by a re-delivered event.

A result the station flagged (failed validation or a cheat) is hidden in the
active event as soon as it arrives, so it never reaches the highscore on its
own: unhiding the game in the admin is the release.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from nestris_ltm.db.models import EventHiddenGame, Game, GameCheat, Station
from nestris_ltm.ingest.payloads import (
    CheatPayload,
    GameEndPayload,
    GameStartPayload,
    SyncedGamePayload,
)
from nestris_ltm.services import audit, demo, events, game_admin
from nestris_ltm.services.players import resolve_card
from nestris_ltm.services.station_players import player_at


async def ensure_station(session: AsyncSession, station_id: str) -> None:
    await session.execute(
        insert(Station).values(id=station_id).on_conflict_do_nothing(index_elements=[Station.id])
    )


async def _card_player(
    session: AsyncSession, payload: GameStartPayload | GameEndPayload | CheatPayload
) -> tuple[int | None, str | None, str | None]:
    card = payload.player
    if card is None:
        return None, None, None
    player_id = await resolve_card(session, card.uid, card.name)
    return player_id, card.name, card.uid


async def record_game_start(session: AsyncSession, payload: GameStartPayload) -> int:
    """Create the game as ``live``; a no-op if it already exists. Returns its id."""
    await ensure_station(session, payload.station)
    player_id, card_name, card_uid = await _card_player(session, payload)
    if player_id is None:
        player_id = await player_at(session, payload.station, payload.started_at)
    await session.execute(
        insert(Game)
        .values(
            external_id=payload.game_id,
            station_id=payload.station,
            player_id=player_id,
            card_name=card_name,
            card_uid=card_uid,
            status="live",
            source="station",
            started_at=payload.started_at,
            start_level=payload.start_level,
        )
        .on_conflict_do_nothing(index_elements=[Game.external_id])
    )
    # A station runs one game at a time: earlier games still marked live
    # never got their game_end (power cut, crash) and are closed now.
    await session.execute(
        update(Game)
        .where(
            Game.station_id == payload.station,
            Game.status == "live",
            Game.external_id != payload.game_id,
            Game.started_at < payload.started_at,
        )
        .values(status="abandoned", updated_at=func.now())
    )
    return await _game_id(session, payload.game_id)


async def record_game_end(
    session: AsyncSession, payload: GameEndPayload, *, synced: bool = False
) -> int:
    """Finalize the game (creating it if ``game_start`` never arrived).

    ``synced``: the game comes from a station's sync push
    (``record_synced_game``): its player is the station's decision (by
    nickname) and replaces the stored one, and a flagged result is held in
    the event the game was *played* in, which may lie days back.
    """
    await ensure_station(session, payload.station)
    if synced:
        assert isinstance(payload, SyncedGamePayload)
        nickname = payload.nickname
        player_id = await resolve_card(session, None, nickname) if nickname else None
        card_name = card_uid = None
    else:
        player_id, card_name, card_uid = await _card_player(session, payload)
        if player_id is None:
            # Put there by hand. At the end of the game, as an entry made (or
            # removed) during a game counts for that game.
            player_id = await player_at(session, payload.station, payload.ended_at)
    earlier_status = await session.scalar(
        select(Game.status).where(Game.external_id == payload.game_id)
    )
    values = {
        "station_id": payload.station,
        "player_id": player_id,
        "card_name": card_name,
        "card_uid": card_uid,
        "status": "finished",
        "source": "station",
        "started_at": payload.started_at,
        "ended_at": payload.ended_at,
        "duration_s": payload.duration_s,
        "active_seconds": payload.active_seconds,
        "end_reason": payload.end_reason,
        "start_level": payload.start_level,
        "end_level": payload.end_level,
        "score": payload.score,
        "lines": payload.lines,
        "clears_single": payload.clears.single,
        "clears_double": payload.clears.double,
        "clears_triple": payload.clears.triple,
        "clears_tetris": payload.clears.tetris,
        "tetris_rate": payload.tetris_rate,
        "burn": payload.burn,
        "max_drought": payload.max_drought,
        "pieces": payload.pieces,
        "pps": payload.pps,
        "cheated": payload.cheated,
        "cheat_points": payload.cheat_points,
        "valid": payload.valid,
        "validation": payload.validation.model_dump(),
        "raw_end": payload.model_dump(mode="json", by_alias=True),
    }
    stmt = insert(Game).values(external_id=payload.game_id, **values)
    update_set: dict[str, Any] = {
        k: stmt.excluded[k] for k in values if k not in ("player_id", "source")
    }
    if synced:
        # The station is the master of its games' players (late claims,
        # reassignments at the station); crew edits here still win (is_edited).
        update_set["player_id"] = stmt.excluded.player_id
    else:
        # Keep a player assigned earlier (game_start or the crew); fill it if missing.
        update_set["player_id"] = func.coalesce(Game.player_id, stmt.excluded.player_id)
    update_set["updated_at"] = func.now()
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[Game.external_id],
            set_=update_set,
            where=Game.is_edited.is_(False),
        )
    )
    game_id = await _game_id(session, payload.game_id)
    # An attract-mode demo from a station before 0.4.0: flagged, never held
    # for review (it counts nowhere anyway).
    if await demo.check_game(session, game_id):
        return game_id
    # A re-delivered result must not hide a game the crew already released.
    if earlier_status != "finished":
        await _hold_for_review(session, game_id, payload)
    return game_id


async def record_synced_game(session: AsyncSession, payload: SyncedGamePayload) -> int | None:
    """Apply a station's sync push: upsert the finished game, or delete it.

    Never touches a live game of the station (an old ``started_at`` does not
    close anything). A delete only removes a game of this station that the
    crew has not edited here; returns None when the game is gone.
    """
    if not payload.deleted:
        return await record_game_end(session, payload, synced=True)
    game = await session.scalar(select(Game).where(Game.external_id == payload.game_id))
    if game is None:
        return None
    if game.station_id != payload.station or game.is_edited:
        # Kept: the crew's edit (or another station's game) wins.
        return game.id
    await game_admin.delete_games(session, [game], actor=f"station:{payload.station}")
    return None


async def _hold_for_review(session: AsyncSession, game_id: int, payload: GameEndPayload) -> None:
    reasons = []
    if not payload.valid:
        reasons.append("Validierung fehlgeschlagen")
    if payload.cheated:
        reasons.append(f"{payload.cheated}x Cheat erkannt")
    # Held in the event the game was played in (by time), not the active one.
    event = await events.event_at(session, payload.started_at)
    if not reasons or event is None:
        return
    reason = "Prüfung nötig: " + ", ".join(reasons)
    await session.execute(
        insert(EventHiddenGame)
        .values(event_id=event.id, game_id=game_id, reason=reason)
        .on_conflict_do_nothing(index_elements=[EventHiddenGame.event_id, EventHiddenGame.game_id])
    )
    await audit.record(
        session, actor="station", action="hide", entity="game", entity_id=game_id,
        after={"event_id": event.id, "reason": reason},
    )  # fmt: skip


async def record_cheat(session: AsyncSession, payload: CheatPayload) -> int:
    """Store a cheat detection; the game row is created if it is still missing."""
    game_id = await _game_id_or_none(session, payload.game_id)
    if game_id is None:
        # Cheat before game_start (out-of-order delivery): create a stub game.
        game_id = await record_game_start(
            session,
            GameStartPayload(
                game_id=payload.game_id,
                station=payload.station,
                player=payload.player,
                started_at=payload.ts,
            ),
        )
    await session.execute(
        insert(GameCheat)
        .values(
            game_id=game_id,
            ts=payload.ts,
            cheated=payload.cheated,
            count=payload.count,
            points=payload.points,
            score_before=payload.score_before,
            score_after=payload.score_after,
            lines_delta=payload.lines_delta,
        )
        .on_conflict_do_nothing(constraint="uq_game_cheats_game_ts")
    )
    await session.execute(
        update(Game)
        .where(Game.id == game_id, Game.status == "live", Game.is_edited.is_(False))
        .values(cheated=func.greatest(Game.cheated, payload.cheated), updated_at=func.now())
    )
    return game_id


async def abandon_stale_games(session: AsyncSession, older_than: timedelta) -> int:
    """Mark live games that never received a ``game_end`` as abandoned."""
    cutoff = datetime.now(UTC) - older_than
    result = await session.execute(
        update(Game)
        .where(and_(Game.status == "live", Game.started_at < cutoff))
        .values(status="abandoned", updated_at=func.now())
    )
    return result.rowcount or 0  # type: ignore[attr-defined]


async def _game_id_or_none(session: AsyncSession, external_id: str) -> int | None:
    result = await session.execute(select(Game.id).where(Game.external_id == external_id))
    return result.scalar_one_or_none()


async def _game_id(session: AsyncSession, external_id: str) -> int:
    game_id = await _game_id_or_none(session, external_id)
    if game_id is None:  # pragma: no cover - the upsert above guarantees the row
        raise LookupError(external_id)
    return game_id
