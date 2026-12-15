"""Start, break and end screen (``/screen/<id>``): settings, countdown, logos."""

from __future__ import annotations

import asyncio
import re
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from nestris_ltm.core import screens as core
from nestris_ltm.core.screens import ScreenId, ScreenLook, Screens
from nestris_ltm.db.manager import DatabaseManager
from nestris_ltm.services import app_settings, audit
from nestris_ltm.services.match_lives import MatchLives
from nestris_ltm.services.tournament import TournamentService

SETTINGS_KEY = "obs.screens"
MAX_LOGO_BYTES = 5 * 1024 * 1024
_LOGO_RE = re.compile(r"^[0-9a-f]{16}\.(png|jpg|webp)$")


class ScreenService:
    def __init__(
        self,
        db: DatabaseManager,
        tournament: TournamentService,
        lives: MatchLives,
        data_dir: Path,
    ) -> None:
        self.db = db
        self.tournament = tournament
        self.lives = lives
        self.logo_dir = data_dir / "screens"
        self._screens: Screens | None = None
        self._lock = asyncio.Lock()

    async def settings(self) -> Screens:
        if self._screens is None:
            async with self.db.session() as session:
                self._screens = core.load(await app_settings.get(session, SETTINGS_KEY))
        return self._screens

    async def _change(
        self, change: Callable[[Screens], None], actor: str, action: str, entity_id: str
    ) -> Screens:
        async with self._lock:
            current = await self.settings()
            new = current.model_copy(deep=True)
            change(new)
            before, after = current.model_dump(mode="json"), new.model_dump(mode="json")
            if after == before:
                return current
            async with self.db.session() as session, session.begin():
                await app_settings.put(session, SETTINGS_KEY, after)
                await audit.record(
                    session, actor=actor, action=action, entity="screen", entity_id=entity_id,
                    before=before["screens"].get(entity_id, {"logos": before["logos"]}),
                    after=after["screens"].get(entity_id, {"logos": after["logos"]}),
                )  # fmt: skip
            self._screens = new
            return new

    async def update(self, screen_id: ScreenId, look: ScreenLook, actor: str) -> Screens:
        def change(s: Screens) -> None:
            ends_at = s.screens[screen_id].ends_at
            s.screens[screen_id] = core.Screen(**look.model_dump(), ends_at=ends_at)

        return await self._change(change, actor, "update", screen_id)

    async def countdown(self, screen_id: ScreenId, seconds: int | None, actor: str) -> Screens:
        """Start (again) with this many seconds, or take the countdown away."""
        ends_at = None if seconds is None else datetime.now(UTC) + timedelta(seconds=seconds)

        def change(s: Screens) -> None:
            s.screens[screen_id].ends_at = ends_at

        return await self._change(change, actor, "countdown", screen_id)

    # ------------------------------------------------------------ logos

    def logo_path(self, name: str) -> Path | None:
        path = self.logo_dir / name
        return path if _LOGO_RE.match(name) and path.is_file() else None

    async def add_logo(self, data: bytes, actor: str) -> Screens:
        """Raises ValueError for anything but a PNG/JPEG/WebP image of sane size."""
        kind = core.image_type(data)
        if kind is None:
            raise ValueError("only PNG, JPEG and WebP images")
        if len(data) > MAX_LOGO_BYTES:
            raise ValueError("the image is larger than 5 MB")
        if len((await self.settings()).logos) >= core.MAX_LOGOS:
            raise ValueError(f"at most {core.MAX_LOGOS} images")
        name = f"{secrets.token_hex(8)}.{kind}"

        def store() -> None:
            self.logo_dir.mkdir(parents=True, exist_ok=True)
            (self.logo_dir / name).write_bytes(data)

        await asyncio.to_thread(store)
        return await self._change(lambda s: s.logos.append(name), actor, "add_logo", "logos")

    async def remove_logo(self, name: str, actor: str) -> Screens:
        """Raises KeyError for an unknown image."""
        if name not in (await self.settings()).logos:
            raise KeyError(name)
        out = await self._change(lambda s: s.logos.remove(name), actor, "remove_logo", "logos")
        if (path := self.logo_path(name)) is not None:
            await asyncio.to_thread(path.unlink, missing_ok=True)
        return out

    # ------------------------------------------------------------ display

    async def view(self, screen_id: ScreenId) -> dict[str, Any]:
        """Everything the page shows; polled, so nothing here asks the database
        once the settings are loaded."""
        settings = await self.settings()
        screen = settings.screens[screen_id]
        out: dict[str, Any] = {
            "screen": screen.model_dump(mode="json"),
            "now": datetime.now(UTC).isoformat(),
            "highscore": [],
            "next_match": None,
            "logos": [],
        }
        if screen.show_highscore:
            out["highscore"] = [
                {"rank": r["rank"], "nickname": r["nickname"], "score": r["score"]}
                for r in self.tournament.leaderboard[: screen.highscore_count]
            ]
        if screen.show_next_match:
            out["next_match"] = core.next_match(self.lives.matches())
        if screen.show_logos:
            out["logos"] = [f"/screen-logos/{name}" for name in settings.logos]
        return out
