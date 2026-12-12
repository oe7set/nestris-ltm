"""Events (tournament editions) and their time window.

Games are assigned to events by time alone: a game belongs to an event when
its ``started_at`` lies inside the event's *effective* window
``[starts_at, end)``. ``end`` is the earlier of ``ends_at`` and the start of
the next event; an event without ``ends_at`` therefore ends when the next one
starts, and is open only while it is the newest. So every moment, and every
game, belongs to at most one event. There is no foreign key, so moving a
window re-scopes the data without touching games.

The *active* event is not chosen by hand: it is the event whose window
contains the current time (none in a gap or before the first event). The
``events.is_active`` column is no longer read.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import ColumnElement, and_, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from nestris_ltm.db.models import Event, Game


async def active_event(session: AsyncSession, now: datetime | None = None) -> Event | None:
    """The running event: the one whose effective window contains ``now``."""
    return await event_at(session, now or datetime.now(UTC))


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
