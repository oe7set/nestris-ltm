"""Events (tournament editions) and their time window.

Games are assigned to events by time alone: a game belongs to an event when
its ``started_at`` lies inside the event's *effective* window
``[starts_at, end)``. ``end`` is the earlier of ``ends_at`` and the start of
the next event; an event without ``ends_at`` therefore ends when the next one
starts, and is open only while it is the newest. So every moment, and every
game, belongs to at most one event. There is no foreign key, so moving a
window re-scopes the data without touching games.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ColumnElement, and_, func, or_, select, true, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from nestris_ltm.db.models import Event, Game


async def active_event(session: AsyncSession) -> Event | None:
    return await session.scalar(select(Event).where(Event.is_active.is_(True)))


def effective_end(ends_at: datetime | None, next_start: datetime | None) -> datetime | None:
    """The end of an event's window: its own end or the next event's start."""
    if ends_at is None:
        return next_start
    if next_start is None:
        return ends_at
    return min(ends_at, next_start)


def _next_start_sql(starts_at: ColumnElement[datetime] | datetime) -> ColumnElement[datetime]:
    later = aliased(Event)
    return select(func.min(later.starts_at)).where(later.starts_at > starts_at).scalar_subquery()


async def next_start(session: AsyncSession, event: Event) -> datetime | None:
    """Start of the event after ``event`` (None: it is the newest)."""
    return await session.scalar(
        select(func.min(Event.starts_at)).where(Event.starts_at > event.starts_at)
    )


async def window_end(session: AsyncSession, event: Event) -> datetime | None:
    """The effective end of ``event`` (None: open end)."""
    return effective_end(event.ends_at, await next_start(session, event))


async def event_at(session: AsyncSession, ts: datetime) -> Event | None:
    """The event whose effective window contains ``ts``.

    That is the newest event started at or before ``ts``, unless its own
    ``ends_at`` already passed (a gap between two events).
    """
    event = await session.scalar(
        select(Event)
        .where(Event.starts_at <= ts)
        .order_by(Event.starts_at.desc(), Event.id.desc())
        .limit(1)
    )
    if event is None or (event.ends_at is not None and event.ends_at <= ts):
        return None
    return event


def in_window(event: Event | None) -> ColumnElement[bool]:
    """SQL condition: the game started inside the event's effective window.

    All games if ``event`` is None. The next event's start is a subquery, so
    the condition stays correct inside any statement.
    """
    if event is None:
        return true()
    upper = _next_start_sql(event.starts_at)
    if event.ends_at is not None:
        # LEAST ignores NULL in PostgreSQL: no next event = own end.
        upper = func.least(event.ends_at, upper)
    return and_(
        Game.started_at >= event.starts_at,
        or_(upper.is_(None), Game.started_at < upper),
    )


async def activate(session: AsyncSession, event_id: int) -> None:
    # Two statements in one transaction: the partial unique index allows
    # only one active event at any point.
    await session.execute(
        update(Event).where(Event.is_active.is_(True), Event.id != event_id).values(is_active=False)
    )
    await session.execute(update(Event).where(Event.id == event_id).values(is_active=True))
