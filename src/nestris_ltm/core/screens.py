"""Start, break and end screen: their settings (pure, validated).

Stored as one JSON object in the ``settings`` table (key ``obs.screens``).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ScreenId = Literal["start", "break", "end"]
SCREEN_IDS: tuple[ScreenId, ...] = ("start", "break", "end")
MAX_LOGOS = 30


class ScreenLook(BaseModel):
    """What the editor changes (the running countdown is separate)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="", max_length=60)
    subtitle: str = Field(default="", max_length=160)
    lang: Literal["de", "en"] = "de"
    background: Literal["dark", "transparent"] = "dark"
    countdown_label: str = Field(default="", max_length=60)
    # Shown when the countdown reached zero.
    countdown_done: str = Field(default="", max_length=60)
    show_highscore: bool = True
    highscore_count: int = Field(default=5, ge=3, le=10)
    show_next_match: bool = True
    show_logos: bool = True
    logo_seconds: int = Field(default=8, ge=3, le=120)


class Screen(ScreenLook):
    ends_at: datetime | None = None


class Screens(BaseModel):
    screens: dict[ScreenId, Screen]
    logos: list[str] = []  # file names, in the order they are shown


def defaults() -> Screens:
    return Screens(
        screens={
            "start": Screen(
                title="RETROVERSE",
                subtitle="Classic NES Tetris Turnier",
                countdown_label="Start in",
                countdown_done="Gleich geht's los!",
            ),
            "break": Screen(
                title="PAUSE",
                subtitle="Wir sind gleich zurück",
                countdown_label="Weiter in",
                countdown_done="Gleich geht's weiter!",
            ),
            "end": Screen(
                title="DANKE!",
                subtitle="Danke fürs Zuschauen und Mitspielen",
                show_next_match=False,
            ),
        }
    )


def load(stored: dict[str, Any] | None) -> Screens:
    """Stored settings on top of the defaults (a missing screen is filled in)."""
    base = defaults()
    if stored:
        saved = Screens.model_validate({"screens": {}, **stored})
        base.screens.update(saved.screens)
        base.logos = saved.logos
    return base


def next_match(matches: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    """The match to announce: open, both players known, not on a stage yet;
    if every open match is on one, the first of those."""
    ready = [m for m in matches if m["winner_id"] is None and len(m["players"]) == 2]
    waiting = [m for m in ready if not m.get("bound")]
    chosen = min(waiting or ready, key=lambda m: m["round"], default=None)
    if chosen is None:
        return None
    return {
        "round_name": chosen["round_name"],
        "players": [p["nickname"] for p in chosen["players"]],
    }


def image_type(data: bytes) -> str | None:
    """File extension of a PNG, JPEG or WebP image by its content, else None."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None
