"""Players put on a station by hand, for stations without a card.

An assignment works like a card: name, match, hearts and the games count for
that player. It lasts until a card with a name is put on the reader or the
crew removes it, also over a restart. Ended assignments are kept: a result
delivered late is credited to whoever was at the station when it ended.

The hub holds the open assignments (``LiveHub.set_manual_player``), the
database is the truth after a restart. A card ends an assignment in the hub
at once and in the database as soon as that is reachable (``_ended``).
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy import ColumnElement, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from nestris_ltm.db.manager import DatabaseManager
from nestris_ltm.db.models import Game, Player, Station, StationAssignment
from nestris_ltm.live.hub import LiveHub
from nestris_ltm.services import audit, players

log = structlog.get_logger(__name__)

RECONCILE_S = 30.0
RETRY_S = 5.0


class AssignError(Exception):
    """The player cannot be put there; ``code`` is for the UI."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


async def player_at(session: AsyncSession, station_id: str, when: datetime) -> int | None:
    """The player assigned by hand to a station at that moment."""
    player_id: int | None = await session.scalar(
        select(StationAssignment.player_id)
        .join(Player, Player.id == StationAssignment.player_id)
        .where(
            StationAssignment.station_id == station_id,
            StationAssignment.assigned_at <= when,
            or_(StationAssignment.ended_at.is_(None), StationAssignment.ended_at > when),
            Player.deleted_at.is_(None),
        )
        .order_by(StationAssignment.assigned_at.desc())
        .limit(1)
    )
    return player_id


class StationPlayers:
    def __init__(self, db: DatabaseManager, hub: LiveHub) -> None:
        self.db = db
        self.hub = hub
        # Ended by a card, not stored yet: station id -> when.
        self._ended: dict[str, datetime] = {}
        self._lock = asyncio.Lock()
        self._wake = asyncio.Event()
        hub.add_listener(self._on_hub_message)

    # ------------------------------------------------------------ cards

    def _on_hub_message(self, message: dict[str, Any]) -> None:
        if message.get("type") != "station":
            return
        card = self.hub.station(message["station"])
        if card.card_nickname is None:
            return  # no card, or a blank one
        player_id = card.card_player_id
        for state in self.hub.stations():
            if state.manual_nickname is None:
                continue
            # The card replaces the entry of its station, and its player
            # cannot sit at a second one.
            if state is card or (player_id is not None and state.manual_player_id == player_id):
                self._ended[state.id] = datetime.now(UTC)
                self.hub.set_manual_player(state.id, None)
                self._wake.set()

    # ------------------------------------------------------------ by hand

    async def assign(
        self, station_id: str, *, player_id: int | None, nickname: str | None, actor: str
    ) -> dict[str, Any]:
        """Put a player on a station; an unknown nickname becomes a new player."""
        async with self._lock:
            state = self.hub.station(station_id)
            self._refuse_card(station_id)
            old_id = state.manual_player_id
            async with self.db.session() as session, session.begin():
                await self._store_ended(session)
                if await session.get(Station, station_id) is None:
                    raise LookupError(f"no station {station_id!r}")
                if player_id is None:
                    player_id = await players.resolve_card(session, None, nickname)
                player = await session.get(Player, player_id) if player_id is not None else None
                if player is None or player.deleted_at is not None:
                    raise LookupError("player not found")
                name = player.nickname
                for other in self.hub.stations():
                    if other.id != station_id and other.card_player_id == player.id:
                        where = (other.status.name if other.status else None) or other.id
                        raise AssignError("card_elsewhere", f"{name}: card is on {where}")
                moved = [
                    s.id
                    for s in self.hub.stations()
                    if s.id != station_id and s.manual_player_id == player.id
                ]
                now = datetime.now(UTC)
                await session.execute(
                    update(StationAssignment)
                    .where(
                        StationAssignment.station_id.in_([station_id, *moved]),
                        StationAssignment.ended_at.is_(None),
                    )
                    .values(ended_at=now)
                )
                await session.flush()
                session.add(
                    StationAssignment(
                        station_id=station_id, player_id=player.id, assigned_at=now,
                        actor=actor[:64],
                    )
                )  # fmt: skip
                await self._credit_running(session, station_id, player.id, old_id)
                for other_id in moved:
                    await self._credit_running(session, other_id, None, player.id)
                await audit.record(
                    session, actor=actor, action="assign_player", entity="station",
                    entity_id=station_id, before={"player_id": old_id},
                    after={"player_id": player.id, "nickname": name, "moved_from": moved},
                )  # fmt: skip
                assigned = player.id
            for other_id in moved:
                self.hub.set_manual_player(other_id, None)
            # A card put down meanwhile ends this at once (_on_hub_message).
            self.hub.set_manual_player(station_id, name, assigned)
        return {"id": assigned, "name": name, "moved_from": moved}

    async def clear(self, station_id: str, *, actor: str) -> bool:
        """Remove the player put there by hand; False if there was none."""
        async with self._lock:
            old_id = self.hub.station(station_id).manual_player_id
            if old_id is None:
                return False
            async with self.db.session() as session, session.begin():
                await self._store_ended(session)
                await session.execute(
                    update(StationAssignment)
                    .where(
                        StationAssignment.station_id == station_id,
                        StationAssignment.ended_at.is_(None),
                    )
                    .values(ended_at=datetime.now(UTC))
                )
                await self._credit_running(session, station_id, None, old_id)
                await audit.record(
                    session, actor=actor, action="clear_player", entity="station",
                    entity_id=station_id, before={"player_id": old_id},
                )  # fmt: skip
            self.hub.set_manual_player(station_id, None)
        return True

    def _refuse_card(self, station_id: str) -> None:
        card = self.hub.station(station_id).card_nickname
        if card is not None:
            raise AssignError("card_present", f"the card of {card} is on the reader")

    async def _credit_running(
        self, session: AsyncSession, station_id: str, player_id: int | None, old_id: int | None
    ) -> None:
        """The game being played follows the entry (unless a card started it).

        Not through ``game_admin.assign_games``: that marks the game as edited
        and its result would no longer be stored.
        """
        live = self.hub.station(station_id).live
        if (
            live is None
            or live.game_id is None
            or live.demo
            or live.game_state not in ("in_game", "paused")
        ):
            return
        whose: ColumnElement[bool] = Game.player_id.is_(None)
        if old_id is not None:
            whose = or_(whose, (Game.player_id == old_id) & Game.card_name.is_(None))
        await session.execute(
            update(Game)
            .where(
                Game.external_id == live.game_id,
                Game.status == "live",
                Game.is_edited.is_(False),
                whose,
            )
            .values(player_id=player_id)
        )

    # ------------------------------------------------------------ database

    async def _store_ended(self, session: AsyncSession) -> None:
        for station_id, when in list(self._ended.items()):
            await session.execute(
                update(StationAssignment)
                .where(
                    StationAssignment.station_id == station_id,
                    StationAssignment.ended_at.is_(None),
                    StationAssignment.assigned_at <= when,
                )
                .values(ended_at=when)
            )

    async def reload(self) -> None:
        """Bring hub and database in line (start, renamed or deleted players)."""
        async with self._lock:
            stored = dict(self._ended)
            async with self.db.session() as session, session.begin():
                await self._store_ended(session)
                gone = select(Player.id).where(Player.deleted_at.is_not(None))
                await session.execute(
                    update(StationAssignment)
                    .where(
                        StationAssignment.ended_at.is_(None),
                        StationAssignment.player_id.in_(gone),
                    )
                    .values(ended_at=datetime.now(UTC))
                    .execution_options(synchronize_session=False)
                )
                rows = await session.execute(
                    select(StationAssignment.station_id, Player.id, Player.nickname)
                    .join(Player, Player.id == StationAssignment.player_id)
                    .where(StationAssignment.ended_at.is_(None))
                )
                open_now = {station: (pid, name) for station, pid, name in rows}
            for station_id, when in stored.items():
                if self._ended.get(station_id) == when:
                    del self._ended[station_id]
            for state in self.hub.stations():
                if state.manual_nickname is not None and state.id not in open_now:
                    self.hub.set_manual_player(state.id, None)
            for station_id, (pid, name) in open_now.items():
                if station_id not in self._ended:  # a card came in between
                    self.hub.set_manual_player(station_id, name, pid)

    async def run(self) -> None:
        while True:
            if not await self.db.wait_ready(within_s=RETRY_S):
                continue
            self._wake.clear()
            try:
                await self.reload()
                pause = RECONCILE_S
            except Exception as exc:
                log.warning("station players not in line with the database", error=repr(exc))
                pause = RETRY_S
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), pause)
