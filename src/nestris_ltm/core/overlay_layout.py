"""Own overlay layouts built in the layout builder (``overlay_layouts``).

A definition places elements on the 1920x1080 stage. Elements of a player
refer to a *slot*, head-to-head elements (difference, diff graph) to a
*pair* of slots; the pairs also decide which slots play their rounds
together (``services/scenes.py``), exactly like the built-in layouts.

Everything is validated here (also what an import brings): known element
types, properties per type, unique ids, slots/pairs in range, rectangles on
the stage. ``migrate`` upgrades older schema versions.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from nestris_ltm.core.layouts import Layout

SCHEMA_VERSION = 1
CANVAS_W, CANVAS_H = 1920, 1080
MAX_SLOTS = 8
MAX_PAIRS = 4
MAX_ELEMENTS = 300
# Elements may stick out of the stage a little (shadows, bleed), not more.
MARGIN_W, MARGIN_H = CANVAS_W // 10, CANVAS_H // 10
MIN_SIZE = 8
HEX_COLOR = r"^#[0-9a-fA-F]{6}$"
# The box behind an element's content: "none" (bare, e.g. inside a frame
# element), "nes" (the standard frame of the style) or "panel" (thin line).
# None = the standard frame, or none when an older ``boxed`` says False.
FrameKind = Literal["none", "nes", "panel"]
ID_PATTERN = r"^[A-Za-z0-9_-]{1,32}$"

Align = Literal["left", "center", "right"]
StatField = Literal[
    "score",
    "lines",
    "level",
    "start_level",
    "trt",
    "drought",
    "burn",
    "pace",
    "gap",
    "pieces",
    "to_advance",
    "tetris_gap",
]
# Colour of a player's side: a (left / slot 1 of a pair), b, or the accent.
Tone = Literal["a", "b", "accent"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Text(_Strict):
    """How the text of an element is sized (overlay ``lib/fit.ts``).

    ``text_mode`` None = "stable": the size comes from ``chars`` reserved
    characters (a default per element), so it does not jump while a score
    grows or names change. "fixed" uses ``text_size`` px, "fit" the text
    shown right now (the behaviour before 0.7).
    """

    text_mode: Literal["stable", "fixed", "fit"] | None = None
    text_size: int | None = Field(default=None, ge=8, le=200)
    chars: int | None = Field(default=None, ge=1, le=32)


# ---------------------------------------------------------------- element properties


class BoardProps(_Strict):
    # "contain" (None): the playfield keeps its proportions inside the box;
    # "stretch": it fills the box (cells no longer square).
    fit: Literal["contain", "stretch"] | None = None


class NextProps(_Strict):
    show_label: bool = True
    frame: FrameKind | None = None


class StatProps(_Text):
    field: StatField = "score"
    label: str | None = Field(default=None, max_length=24)  # None = the standard label
    show_label: bool = True
    align: Align = "left"
    color: str | None = Field(default=None, pattern=HEX_COLOR)
    # False: no own panel (the value sits inside a frame element, like the
    # stats panel of the built-in layouts).
    boxed: bool | None = None  # None = True (keeps older definitions unchanged)
    frame: FrameKind | None = None  # wins over ``boxed``
    # True: the value lights up while this player leads the pair.
    highlight: bool | None = None


class NameProps(_Text):
    # "station": the name of the slot's station instead of the player's.
    show: Literal["player", "station"] | None = None
    align: Align = "left"
    show_rank: bool = False
    boxed: bool | None = None  # None = True (keeps older definitions unchanged)
    frame: FrameKind | None = None  # wins over ``boxed``


class HeartsProps(_Strict):
    align: Align = "left"


class NametagProps(_Text):
    align: Align = "center"
    show_round: bool = False
    frame: FrameKind | None = None
    # "reserve" (None): the hearts row keeps its room while there are none
    # (stable/fixed text); "collapse": the name grows into the free room.
    rows: Literal["reserve", "collapse"] | None = None


class CameraProps(_Strict):
    framed: bool = True


class VersusProps(_Strict):
    pass


class LeadBarProps(_Strict):
    """Tug of war: the bar grows towards the losing side with the lead."""

    frame: FrameKind | None = None
    show_value: bool | None = None  # None = True: the lead in points on the bar
    flip: bool | None = None  # the pair's first player is on the right
    # None: every player keeps the colour of their side. Else the colours follow
    # the lead: the leader good, the other bad or neutral; a tie is neutral.
    color_mode: Literal["good_bad", "good_neutral"] | None = None
    color_lead: str | None = Field(default=None, pattern=HEX_COLOR)
    color_behind: str | None = Field(default=None, pattern=HEX_COLOR)
    color_neutral: str | None = Field(default=None, pattern=HEX_COLOR)


class DiffGraphProps(_Strict):
    frame: FrameKind | None = None


class TitleProps(_Text):
    text: str | None = Field(default=None, max_length=64)  # None = scene title / round name
    align: Align = "center"
    frame: FrameKind | None = None


class RoundProps(_Text):
    align: Align = "center"
    frame: FrameKind | None = None


class TextProps(_Strict):
    text: str = Field(min_length=1, max_length=200)
    align: Align = "left"
    size: int = Field(default=24, ge=8, le=160)
    color: str | None = Field(default=None, pattern=HEX_COLOR)
    tone: Tone | None = None  # ``color`` wins


class FrameProps(_Strict):
    style: Literal["nes", "panel"] = "nes"
    tone: Tone | None = None  # border colour


class ImageProps(_Strict):
    """An uploaded picture (``core/images.py``), known by its SHA-256."""

    image: str = Field(pattern=r"^[0-9a-f]{64}$")
    # None = "contain" (whole picture), "cover" fills and crops, "stretch" distorts.
    fit: Literal["contain", "cover", "stretch"] | None = None
    opacity: int | None = Field(default=None, ge=0, le=100)  # percent, None = 100
    radius: int | None = Field(default=None, ge=0, le=540)  # rounded corners in px


class RankingProps(_Text):
    # Standings of all slots by score, marked by the round mode (advance/out).
    direction: Literal["row", "column"] = "row"
    align: Align = "center"
    show_points: bool | None = None  # None = True
    frame: FrameKind | None = None  # of every entry


PROPS: dict[str, type[_Strict]] = {
    "board": BoardProps,
    "next": NextProps,
    "stat": StatProps,
    "name": NameProps,
    "hearts": HeartsProps,
    "nametag": NametagProps,
    "camera": CameraProps,
    "versus": VersusProps,
    "diff_graph": DiffGraphProps,
    "lead_bar": LeadBarProps,
    "title": TitleProps,
    "round": RoundProps,
    "text": TextProps,
    "frame": FrameProps,
    "ranking": RankingProps,
    "image": ImageProps,
}
SLOT_TYPES = frozenset({"board", "next", "stat", "name", "hearts", "nametag", "camera"})
PAIR_TYPES = frozenset({"versus", "diff_graph", "lead_bar"})
# A round element may show the round of one pair (else the scene's first group).
OPTIONAL_PAIR_TYPES = frozenset({"round"})
ElementType = Literal[
    "board", "next", "stat", "name", "hearts", "nametag", "camera",
    "versus", "diff_graph", "lead_bar", "title", "round", "text", "frame", "ranking",
    "image",
]  # fmt: skip


class Element(_Strict):
    id: str = Field(pattern=ID_PATTERN)
    type: ElementType
    slot: int | None = Field(default=None, ge=0, lt=MAX_SLOTS)
    pair: int | None = Field(default=None, ge=0, lt=MAX_PAIRS)
    x: int = Field(ge=-MARGIN_W, le=CANVAS_W + MARGIN_W)
    y: int = Field(ge=-MARGIN_H, le=CANVAS_H + MARGIN_H)
    w: int = Field(ge=MIN_SIZE, le=CANVAS_W + 2 * MARGIN_W)
    h: int = Field(ge=MIN_SIZE, le=CANVAS_H + 2 * MARGIN_H)
    z: int = Field(default=0, ge=-1000, le=1000)
    hidden: bool = False
    locked: bool = False
    # Name of the layer in the editor; None = its type (the overlay never reads it).
    name: str | None = Field(default=None, max_length=48)
    props: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self) -> Element:
        if self.type in SLOT_TYPES:
            if self.slot is None:
                raise ValueError(f"{self.type} element {self.id!r} needs a slot")
            if self.pair is not None:
                raise ValueError(f"{self.type} element {self.id!r} takes a slot, not a pair")
        elif self.type in PAIR_TYPES:
            if self.pair is None:
                raise ValueError(f"{self.type} element {self.id!r} needs a pair")
            if self.slot is not None:
                raise ValueError(f"{self.type} element {self.id!r} takes a pair, not a slot")
        elif self.slot is not None or (
            self.pair is not None and self.type not in OPTIONAL_PAIR_TYPES
        ):
            raise ValueError(f"{self.type} element {self.id!r} takes no slot/pair")
        if self.x + self.w < -MARGIN_W or self.x > CANVAS_W + MARGIN_W:
            raise ValueError(f"element {self.id!r} lies outside the stage")
        if self.y + self.h < -MARGIN_H or self.y > CANVAS_H + MARGIN_H:
            raise ValueError(f"element {self.id!r} lies outside the stage")
        # Normalized properties (defaults filled in, unknown keys rejected).
        self.props = PROPS[self.type].model_validate(self.props).model_dump(exclude_none=True)
        return self


MAX_LINKS = 16


class SlotLink(_Strict):
    """A linked slot (or pair): its elements are copies of ``from``'s.

    Editor information only (admin ``lib/editor/links.ts``): the copies are
    stored as ordinary elements, the overlay never reads this.
    """

    from_: int = Field(alias="from", ge=0, lt=MAX_SLOTS)
    to: int = Field(ge=0, lt=MAX_SLOTS)
    pair: bool = False
    flip_x: bool = False
    flip_y: bool = False
    dx: int = Field(default=0, ge=-CANVAS_W, le=CANVAS_W)
    dy: int = Field(default=0, ge=-CANVAS_H, le=CANVAS_H)

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Canvas(_Strict):
    w: Literal[1920] = 1920
    h: Literal[1080] = 1080


class LayoutDefinition(_Strict):
    schema_version: Literal[1] = Field(default=1, alias="schema")
    canvas: Canvas = Field(default_factory=Canvas)
    slots: int = Field(ge=1, le=MAX_SLOTS)
    pairs: list[tuple[int, int]] = Field(default_factory=list, max_length=MAX_PAIRS)
    elements: list[Element] = Field(default_factory=list, max_length=MAX_ELEMENTS)
    links: list[SlotLink] | None = Field(default=None, max_length=MAX_LINKS)

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    @field_validator("pairs")
    @classmethod
    def _pairs(cls, pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
        seen: set[int] = set()
        for a, b in pairs:
            if a == b or a in seen or b in seen:
                raise ValueError("every slot belongs to at most one pair, never twice")
            seen.update((a, b))
        return pairs

    @model_validator(mode="after")
    def _check(self) -> LayoutDefinition:
        for a, b in self.pairs:
            if not (0 <= a < self.slots and 0 <= b < self.slots):
                raise ValueError(f"pair ({a}, {b}) refers to a slot beyond {self.slots}")
        ids: set[str] = set()
        for i, e in enumerate(self.elements):
            # "elements[i]:" lets errors() point the builder at the element.
            if e.id in ids:
                raise ValueError(f"elements[{i}]: element id {e.id!r} is used twice")
            ids.add(e.id)
            if e.slot is not None and e.slot >= self.slots:
                raise ValueError(f"elements[{i}]: slot {e.slot + 1} does not exist")
            if e.pair is not None and e.pair >= len(self.pairs):
                raise ValueError(f"elements[{i}]: pair {e.pair + 1} does not exist")
        targets: set[tuple[bool, int]] = set()
        for link in self.links or []:
            size = len(self.pairs) if link.pair else self.slots
            if link.from_ == link.to or link.from_ >= size or link.to >= size:
                raise ValueError(f"link {link.from_ + 1} -> {link.to + 1} is not possible here")
            if (link.pair, link.to) in targets:
                raise ValueError(f"link target {link.to + 1} has two masters")
            targets.add((link.pair, link.to))
        for link in self.links or []:
            if (link.pair, link.from_) in targets:
                raise ValueError(f"link master {link.from_ + 1} is itself linked (no chains)")
        return self

    def dump(self) -> dict[str, Any]:
        """JSON-shaped (pairs as lists), exactly what the database stores."""
        out = self.model_dump(by_alias=True, mode="json")
        for e in out["elements"]:
            if not e["name"]:
                del e["name"]  # like links: stored definitions stay the same
        if self.links is None:
            del out["links"]  # older definitions stay byte for byte the same
        else:
            # Only what differs from a plain copy, like the editor writes it.
            defaults = {"pair": False, "flip_x": False, "flip_y": False, "dx": 0, "dy": 0}
            out["links"] = [
                {k: v for k, v in link.items() if defaults.get(k) != v} for link in out["links"]
            ]
        return out


def migrate(raw: Any) -> dict[str, Any]:
    """Older schema versions -> the current one (only version 1 exists yet)."""
    if not isinstance(raw, dict):
        raise ValueError("a layout definition is a JSON object")
    version = raw.get("schema", SCHEMA_VERSION)
    if version != SCHEMA_VERSION:
        raise ValueError(f"layout schema {version!r} is not supported by this version")
    return raw


def parse(raw: Any) -> LayoutDefinition:
    """Validate a definition (from the builder, the database or an import)."""
    return LayoutDefinition.model_validate(migrate(raw))


_ELEMENT_REF = re.compile(r"elements\[(\d+)\]")


def errors(exc: ValidationError) -> list[dict[str, Any]]:
    """Validation errors for the builder: element index and message."""
    out = []
    for err in exc.errors():
        loc = err.get("loc", ())
        index = loc[1] if len(loc) > 1 and loc[0] == "elements" else None
        if index is None and (m := _ELEMENT_REF.search(str(err.get("msg", "")))):
            index = int(m[1])
        out.append(
            {"element": index, "field": ".".join(str(p) for p in loc), "message": err["msg"]}
        )
    return out


CUSTOM_PREFIX = "custom:"


def layout_key(layout_id: str) -> str:
    return f"{CUSTOM_PREFIX}{layout_id}"


def to_layout(layout_id: str, name: str, description: str, definition: LayoutDefinition) -> Layout:
    """The engine's view of an own layout (slots, pairs) like a built-in one."""
    return Layout(
        id=layout_key(layout_id),
        slots=definition.slots,
        title_de=name,
        title_en=name,
        description_de=description,
        description_en=description,
        pairs=tuple(tuple(p) for p in definition.pairs),  # type: ignore[misc]
        supports_modes=not definition.pairs and definition.slots > 2,
    )
