"""Everything NestrisLTM can show in OBS, as one list.

The OBS plugin (``../obs-nestrisltm``) offers these entries in its source
"NestrisLTM", and the setup in its dock builds OBS scenes from them. The
ids are stored in OBS' scene collections: never rename one.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from typing import Any, Literal

Group = Literal["scene", "view", "screen"]


@dataclass(frozen=True, slots=True)
class CatalogItem:
    id: str
    group: Group
    title_de: str
    title_en: str
    path: str
    edit_path: str = ""  # where the admin UI edits it
    width: int = 1920
    height: int = 1080
    # Offered by the OBS setup (variants to lay over something else are not).
    setup: bool = True

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def title(self, lang: str) -> str:
        return self.title_en if lang == "en" else self.title_de


_VIEW = "/view/highscore"
_VIEW_SETTINGS = "/#/settings?tab=display"

FIXED: tuple[CatalogItem, ...] = (
    CatalogItem("view:both", "view", "Highscore + Turnierbaum", "Highscore + bracket",
                _VIEW, _VIEW_SETTINGS),
    CatalogItem("view:highscore", "view", "Highscore", "Highscore",
                f"{_VIEW}?only=highscore", _VIEW_SETTINGS),
    CatalogItem("view:bracket", "view", "Turnierbaum", "Bracket",
                f"{_VIEW}?only=bracket", _VIEW_SETTINGS),
    CatalogItem("view:highscore-transparent", "view", "Highscore (durchsichtig)",
                "Highscore (transparent)", f"{_VIEW}?only=highscore&transparent=1",
                _VIEW_SETTINGS, setup=False),
    CatalogItem("view:bracket-transparent", "view", "Turnierbaum (durchsichtig)",
                "Bracket (transparent)", f"{_VIEW}?only=bracket&transparent=1",
                _VIEW_SETTINGS, setup=False),
    CatalogItem("screen:start", "screen", "Start", "Start", "/screen/start", "/#/studio/screens"),
    CatalogItem("screen:break", "screen", "Pause", "Break", "/screen/break", "/#/studio/screens"),
    CatalogItem("screen:end", "screen", "Ende", "End", "/screen/end", "/#/studio/screens"),
)  # fmt: skip


def build(scenes: Iterable[tuple[int, str, str, str]]) -> list[CatalogItem]:
    """The catalogue for these scenes (``(id, obs_key, slug, name)``), scenes first.

    The id comes from the fixed key: a new address only changes the path."""
    own = [
        CatalogItem(f"scene:{key}", "scene", name, name, f"/o/{slug}", f"/#/studio/scene/{sid}")
        for sid, key, slug, name in scenes
    ]
    return [*own, *FIXED]


def scene_name(item: CatalogItem, lang: str) -> str:
    """Name of the OBS scene the setup creates for this entry."""
    return f"LTM · {item.title(lang)}"
