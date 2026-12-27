"""Shared fixtures.

Database tests need a PostgreSQL server: set NESTRIS_LTM_TEST_DATABASE_URL to
any database on it (e.g. ``postgresql+asyncpg://postgres:pw@127.0.0.1:5432/postgres``).
Each test session creates and drops its own throwaway databases.
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import asyncpg
import pytest
from sqlalchemy.engine import make_url

from nestris_ltm.config import DatabaseSettings, Settings
from nestris_ltm.db.manager import DatabaseManager
from nestris_ltm.runtime import run_async

TEST_DB_URL = os.environ.get("NESTRIS_LTM_TEST_DATABASE_URL")
# host:port of a broker for the MQTT end-to-end tests.
TEST_MQTT = os.environ.get("NESTRIS_LTM_TEST_MQTT")


def pytest_asyncio_loop_factories(
    config: pytest.Config, item: pytest.Item
) -> dict[str, Callable[[], asyncio.AbstractEventLoop]] | None:
    # Same loop type as production (see runtime.run_async): paho needs a selector loop.
    if sys.platform == "win32":
        return {"selector": asyncio.SelectorEventLoop}
    return None


@pytest.fixture(autouse=True)
def _isolated_config(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> Iterator[None]:
    """Never pick up the developer's real config file or env overrides."""
    for key in list(os.environ):
        if key.startswith("NESTRIS_LTM__"):
            monkeypatch.delenv(key)
    Settings.config_file = None
    yield
    Settings.config_file = None


def _server_settings() -> DatabaseSettings:
    if not TEST_DB_URL:
        pytest.skip("NESTRIS_LTM_TEST_DATABASE_URL not set")
    url = make_url(TEST_DB_URL)
    return DatabaseSettings(
        host=url.host or "127.0.0.1",
        port=url.port or 5432,
        user=url.username or "postgres",
        password=url.password or "",  # type: ignore[arg-type]
        name=url.database or "postgres",
    )


async def _execute(settings: DatabaseSettings, statement: str) -> None:
    conn = await asyncpg.connect(
        host=settings.host,
        port=settings.port,
        user=settings.user,
        password=settings.password.get_secret_value() or None,
        database="postgres",
    )
    try:
        await conn.execute(statement)
    finally:
        await conn.close()


async def drop_database(settings: DatabaseSettings) -> None:
    await _execute(settings, f'DROP DATABASE IF EXISTS "{settings.name}" WITH (FORCE)')


def _run(coro: Coroutine[Any, Any, None]) -> None:
    """Run to completion also when the calling test's loop is already running."""
    with ThreadPoolExecutor(1) as pool:
        pool.submit(run_async, coro).result()


@pytest.fixture(scope="session")
def template_db() -> Iterator[str]:
    """A migrated, empty database; copying it is much faster than migrating."""
    settings = _server_settings().model_copy(update={"name": f"nltm_test_{uuid.uuid4().hex[:12]}"})

    async def build() -> None:
        manager = DatabaseManager(settings)
        try:
            await manager.run_bootstrap()
        finally:
            await manager.dispose()

    _run(build())
    try:
        yield settings.name
    finally:
        _run(drop_database(settings))


@pytest.fixture
async def fresh_db_settings(request: pytest.FixtureRequest) -> AsyncIterator[DatabaseSettings]:
    """Settings for a throwaway database, dropped afterwards: a copy of the
    migrated template, or (``@pytest.mark.unmigrated``) a name that does not
    exist yet."""
    settings = _server_settings().model_copy(update={"name": f"nltm_test_{uuid.uuid4().hex[:12]}"})
    if request.node.get_closest_marker("unmigrated") is None:
        template = request.getfixturevalue("template_db")
        await _execute(settings, f'CREATE DATABASE "{settings.name}" TEMPLATE "{template}"')
    try:
        yield settings
    finally:
        await drop_database(settings)


@pytest.fixture
async def db(fresh_db_settings: DatabaseSettings) -> AsyncIterator[DatabaseManager]:
    """A migrated, ready DatabaseManager on a throwaway database."""
    manager = DatabaseManager(fresh_db_settings)
    await manager.run_bootstrap()
    try:
        yield manager
    finally:
        await manager.dispose()
