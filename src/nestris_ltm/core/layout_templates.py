# ruff: noqa: E501, RUF001  (UI texts read better unwrapped)
"""Layout templates: every important built-in layout as an element definition.

A template is a plain element list on the 1920x1080 stage, so it can be
changed freely in the scene studio. ``builtin`` names the fixed layout
(``core/layouts.py``) a template reproduces: "adapting" a scene with a
built-in layout starts from that template (``services/overlay_layouts.fork``).

The coordinates were measured from the built-in overlay components rendered
at 1920x1080 in the NES style (``getBoundingClientRect`` of board well, next
box, stats panel and cells, camera, versus, graph), so a template looks like
its built-in layout. Every template is a valid ``LayoutDefinition``
(``tests/test_studio.py``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from nestris_ltm.core.overlay_layout import CANVAS_W

Element = dict[str, Any]
Box = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class Template:
    id: str
    name_de: str
    name_en: str
    description_de: str
    description_en: str
    build: Callable[[], dict[str, Any]]
    # The fixed layout this template reproduces (None: a template only).
    builtin: str | None = None
    # Player count, groups the "new scene" dialog (1, 2 or 4).
    players: int = 1
    # Shown first and highlighted in the "new scene" dialog.
    featured: bool = False
    # "player": one player with the opponent (slot 1), for player views; the
    # variants for the left and the right player come in pairs.
    perspective: str | None = None
    side: str | None = None

    def definition(self) -> dict[str, Any]:
        return self.build()

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "name_de": self.name_de, "name_en": self.name_en,
            "description_de": self.description_de, "description_en": self.description_en,
            "builtin": self.builtin, "players": self.players, "featured": self.featured,
            "perspective": self.perspective, "side": self.side,
            "definition": self.definition(),
        }  # fmt: skip


# ---------------------------------------------------------------- building blocks


def _el(
    eid: str, kind: str, box: Box,
    *, slot: int | None = None, pair: int | None = None, **props: Any,
) -> Element:  # fmt: skip
    x, y, w, h = box
    el: Element = {"id": eid, "type": kind, "x": x, "y": y, "w": w, "h": h}
    if slot is not None:
        el["slot"] = slot
    if pair is not None:
        el["pair"] = pair
    if props:
        el["props"] = props
    return el


def _mirror(box: Box, width: int = CANVAS_W, origin: int = 0) -> Box:
    """A box mirrored horizontally inside [origin, origin + width)."""
    x, y, w, h = box
    return (origin + width - (x - origin) - w, y, w, h)


def _shift(box: Box, dx: int = 0, dy: int = 0) -> Box:
    x, y, w, h = box
    return (x + dx, y + dy, w, h)


def _stat(eid: str, slot: int, field: str, box: Box, align: str, **props: Any) -> Element:
    return _el(eid, "stat", box, slot=slot, field=field, align=align, **props)


def _panel_stats(
    s: str, slot: int, panel: Box, name: Box, score: Box, cells: list[tuple[str, Box]],
    align: str, hearts: Box | None = None,
) -> list[Element]:  # fmt: skip
    """The stats panel of the built-in layouts: one frame, the values inside."""
    out = [
        _el(f"panel-{s}", "frame", panel),
        _el(f"name-{s}", "name", name, slot=slot, align=align, boxed=False, show_rank=True),
        _stat(f"score-{s}", slot, "score", score, align, boxed=False, show_label=False),
    ]
    if hearts is not None:
        out.append(_el(f"hearts-{s}", "hearts", hearts, slot=slot, align=align))
    out += [_stat(f"{f}-{s}", slot, f, box, align, boxed=False) for f, box in cells]
    return out


def _side_stats(s: str, slot: int, boxes: dict[str, Box], align: str) -> list[Element]:
    """The narrow stats column of the camera layouts (one box per value).

    Mirrored boxes swap the two halves of a row; the original keeps LINES and
    TRT on the left on both sides, so swap them back.
    """
    if align == "right":
        boxes = dict(boxes)
        for a, b in (("lines", "level"), ("trt", "drought")):
            if a in boxes and b in boxes:
                boxes[a], boxes[b] = boxes[b], boxes[a]
    score = boxes["score"]
    x, y, w, h = score
    out = [
        _el(f"scorebox-{s}", "frame", score),
        _stat(f"score-{s}", slot, "score", (x + 8, y + 4, w - 16, h * 3 // 5), align, boxed=False),
        _stat(f"gap-{s}", slot, "gap", (x + 8, y + h * 3 // 5, w - 16, h * 2 // 5 - 6), align,
              boxed=False, show_label=False),
    ]  # fmt: skip
    for field, box in boxes.items():
        if field == "score":
            continue
        if field == "next":
            out.append(_el(f"next-{s}", "next", box, slot=slot))
        else:
            out.append(_stat(f"{field}-{s}", slot, field, box, align))
    return out


def _definition(slots: int, pairs: list[list[int]], elements: list[Element]) -> dict[str, Any]:
    return {"schema": 1, "slots": slots, "pairs": pairs, "elements": elements}


# ---------------------------------------------------------------- 1 player


def single() -> dict[str, Any]:
    """Like ``Single.svelte``: camera space left, board and stats right."""
    return _definition(1, [], [
        _el("cam", "camera", (40, 40, 860, 484), slot=0, framed=False),
        _el("board", "board", (924, 40, 470, 910), slot=0),
        _el("next", "next", (1404, 40, 174, 116), slot=0),
        *_panel_stats("s0", 0, (1602, 220, 278, 278), (1624, 238, 234, 38), (1624, 286, 234, 38), [
            ("lines", (1624, 334, 109, 32)), ("level", (1749, 334, 109, 32)),
            ("trt", (1624, 372, 109, 32)), ("burn", (1749, 372, 109, 32)),
            ("drought", (1624, 410, 109, 32)), ("pace", (1624, 448, 234, 32)),
        ], "left"),
    ])  # fmt: skip


def single_compact() -> dict[str, Any]:
    """Like ``SingleCompact.svelte``: a narrow strip on the right."""
    return _definition(1, [], [
        *_panel_stats("s0", 0, (1470, 30, 431, 202), (1492, 48, 387, 38), (1492, 96, 387, 38), [
            ("lines", (1492, 144, 186, 32)), ("level", (1694, 144, 186, 32)),
            ("trt", (1492, 182, 186, 32)), ("drought", (1694, 182, 186, 32)),
        ], "left"),
        _el("board", "board", (1470, 248, 302, 582), slot=0),
        _el("next", "next", (1782, 248, 119, 92), slot=0),
    ])  # fmt: skip


def single_cam() -> dict[str, Any]:
    """Large camera on the left, board and every value on the right."""
    return _definition(1, [], [
        _el("tag", "nametag", (40, 40, 768, 112), slot=0),
        _el("cam", "camera", (40, 168, 768, 432), slot=0),
        _el("title", "title", (40, 616, 768, 64)),
        _el("board", "board", (848, 40, 504, 1000), slot=0),
        _stat("score", 0, "score", (1392, 40, 488, 136), "left"),
        _stat("lines", 0, "lines", (1392, 192, 240, 112), "left"),
        _stat("level", 0, "level", (1640, 192, 240, 112), "left"),
        _el("next", "next", (1392, 320, 488, 200), slot=0),
        _stat("trt", 0, "trt", (1392, 536, 240, 112), "left"),
        _stat("drought", 0, "drought", (1640, 536, 240, 112), "left"),
        _stat("burn", 0, "burn", (1392, 664, 240, 112), "left"),
        _stat("pace", 0, "pace", (1640, 664, 240, 112), "left"),
    ])  # fmt: skip


# ---------------------------------------------------------------- 2 players


def one_vs_one() -> dict[str, Any]:
    """Like ``OneVsOne.svelte``: boards outside, stats inside, versus centre."""
    width = 1940  # mirror axis 970: the right board ends at the stage edge

    def side(slot: int, right: bool) -> list[Element]:
        s, align = f"s{slot}", ("right" if right else "left")

        def at(box: Box) -> Box:
            return _mirror(box, width) if right else box

        def cell(box: Box) -> Box:
            # The cell grid is not mirrored, only moved to the other panel.
            return _shift(box, 552) if right else box

        return [
            _el(f"board-{s}", "board", at((20, 86, 365, 705)), slot=slot),
            _el(f"next-{s}", "next", at((395, 86, 140, 102)), slot=slot),
            _el(f"cam-{s}", "camera", at((549, 86, 290, 163)), slot=slot, framed=False),
            *_panel_stats(
                s, slot, at((549, 263, 290, 316)), at((571, 281, 246, 38)), at((571, 367, 246, 38)),
                [
                    ("lines", cell((571, 415, 115, 32))), ("level", cell((702, 415, 115, 32))),
                    ("trt", cell((571, 453, 115, 32))), ("burn", cell((702, 453, 115, 32))),
                    ("drought", cell((571, 491, 115, 32))), ("pace", cell((571, 529, 246, 32))),
                ],
                align, hearts=at((571, 327, 246, 30)),
            ),
        ]  # fmt: skip

    return _definition(2, [[0, 1]], [
        _el("title", "title", (788, 16, 216, 56)),
        _el("round", "round", (1014, 20, 152, 48)),
        *side(0, False),
        *side(1, True),
        _el("versus", "versus", (853, 126, 244, 235), pair=0),
        _el("graph", "diff_graph", (853, 375, 244, 154), pair=0),
    ])  # fmt: skip


def one_vs_one_cam() -> dict[str, Any]:
    """Like ``OneVsOneCam.svelte``: camera | stats | board ‖ board | stats | camera."""

    def side(slot: int, right: bool) -> list[Element]:
        s, align = f"s{slot}", ("right" if right else "left")

        def at(box: Box) -> Box:
            return _mirror(box) if right else box

        return [
            _el(f"tag-{s}", "nametag", at((20, 20, 290, 96)), slot=slot),
            _el(f"cam-{s}", "camera", at((20, 128, 290, 880)), slot=slot, framed=False),
            *_side_stats(s, slot, {
                "score": at((322, 20, 260, 109)),
                "lines": at((322, 139, 125, 70)), "level": at((457, 139, 125, 70)),
                "next": at((322, 219, 260, 94)),
                "trt": at((322, 323, 125, 70)), "drought": at((457, 323, 125, 70)),
                "pace": at((322, 403, 260, 70)), "burn": at((322, 483, 260, 70)),
            }, align),
            _el(f"board-{s}", "board", at((602, 84, 344, 664)), slot=slot),
        ]  # fmt: skip

    return _definition(2, [[0, 1]], [
        *side(0, False),
        *side(1, True),
        _el("title", "title", (738, 18, 284, 56)),
        _el("round", "round", (1032, 22, 152, 48), pair=0),
        _el("versus", "versus", (594, 760, 300, 235), pair=0),
        _el("graph", "diff_graph", (906, 760, 424, 174), pair=0),
    ])  # fmt: skip


# ---------------------------------------------------------------- 4 players


def _quadrant(slot: int, right: bool, top: int, gap_field: str) -> list[Element]:
    """One quadrant of the camera layouts: camera | stats | board, mirrored right."""
    s, align = f"s{slot}", ("right" if right else "left")

    def at(box: Box, mirrored: Box | None = None) -> Box:
        if right:
            box = mirrored if mirrored is not None else _mirror(box)
        return _shift(box, dy=top)

    side = _side_stats(s, slot, {
        "score": at((510, 8, 200, 75)),
        "lines": at((510, 89, 97, 48)), "level": at((613, 89, 97, 48)),
        "next": at((510, 143, 200, 64)),
        "trt": at((510, 213, 97, 48)), "drought": at((613, 213, 97, 48)),
    }, align)  # fmt: skip
    if gap_field != "gap":
        for el in side:
            if el["id"] == f"gap-{s}":
                el["props"]["field"] = gap_field
    return [
        _el(f"tag-{s}", "nametag", at((8, 8, 494, 78)), slot=slot, show_round=True),
        # The camera keeps its place at the outer edge in the right quadrant.
        _el(f"cam-{s}", "camera", at((8, 94, 460, 430), (1452, 94, 460, 430)), slot=slot, framed=False),
        *side,
        _el(f"board-{s}", "board", at((718, 8, 239, 459)), slot=slot),
    ]  # fmt: skip


def two_by_one_vs_one_cam() -> dict[str, Any]:
    """Like ``TwoByOneVsOneCam.svelte``: a quadrant per player, two pairs."""
    elements: list[Element] = []
    for row, top in enumerate((0, 540)):
        elements += _quadrant(2 * row, False, top, "gap") + _quadrant(2 * row + 1, True, top, "gap")
    return _definition(4, [[0, 1], [2, 3]], elements)


def four_players_quadrants() -> dict[str, Any]:
    """A quadrant per player, everyone against everyone, ranking in the middle."""
    elements: list[Element] = []
    for row, top in enumerate((0, 540)):
        elements += _quadrant(2 * row, False, top, "to_advance")
        elements += _quadrant(2 * row + 1, True, top, "to_advance")
    for el in elements:  # nametags show the rank instead of a round
        if el["type"] == "nametag":
            el["props"] = {"show_round": False}
    # Between the rows, between the cameras: names only, the scores are beside the boards.
    elements.append(_el("ranking", "ranking", (480, 474, 960, 68), show_points=False))
    return _definition(4, [], elements)


def two_by_one_vs_one() -> dict[str, Any]:
    """Like ``TwoByOneVsOne.svelte``: two matches side by side."""
    elements: list[Element] = [
        _el("title", "title", (741, 16, 216, 56)),
        _el("round", "round", (967, 20, 212, 48)),
    ]
    for pair, dx in ((0, 0), (1, 968)):
        for slot, right in ((2 * pair, False), (2 * pair + 1, True)):
            s, align = f"s{slot}", ("right" if right else "left")

            def at(box: Box, right: bool = right, dx: int = dx) -> Box:
                return _shift(_mirror(box, 968) if right else box, dx)

            def cell(box: Box, right: bool = right, dx: int = dx) -> Box:
                return _shift(box, dx + (560 if right else 0))

            elements += [
                _el(f"board-{s}", "board", at((16, 86, 260, 500)), slot=slot),
                _el(f"next-{s}", "next", at((286, 86, 106, 86)), slot=slot),
                *_panel_stats(
                    s, slot, at((16, 596, 376, 230)), cell((38, 614, 332, 38)), cell((38, 690, 332, 38)),
                    [
                        ("lines", cell((38, 738, 158, 32))), ("level", cell((212, 738, 158, 32))),
                        ("trt", cell((38, 776, 158, 32))), ("drought", cell((212, 776, 158, 32))),
                    ],
                    align, hearts=cell((38, 660, 332, 20)),
                ),
            ]  # fmt: skip
        elements += [
            _el(f"versus-p{pair}", "versus", _shift((386, 146, 232, 247), dx), pair=pair),
            _el(f"graph-p{pair}", "diff_graph", _shift((386, 403, 180, 114), dx), pair=pair),
        ]
    return _definition(4, [[0, 1], [2, 3]], elements)


def four_players() -> dict[str, Any]:
    """Like ``FourPlayers.svelte``: four columns, ranking at the bottom."""
    elements: list[Element] = [
        _el("title", "title", (594, 12, 216, 56)),
        _el("round", "round", (820, 16, 152, 48)),
        _el("ranking", "ranking", (20, 1016, 1880, 52)),
    ]
    for slot in range(4):
        dx, s = slot * 475, f"s{slot}"
        elements += [
            _el(f"board-{s}", "board", _shift((24, 84, 302, 582), dx), slot=slot),
            _el(f"next-{s}", "next", _shift((336, 84, 119, 92), dx), slot=slot),
            *_panel_stats(
                s, slot, _shift((24, 676, 449, 202), dx), _shift((46, 694, 405, 38), dx),
                _shift((46, 742, 405, 38), dx),
                [
                    ("lines", _shift((46, 790, 194, 32), dx)), ("level", _shift((256, 790, 194, 32), dx)),
                    ("trt", _shift((46, 828, 194, 32), dx)), ("drought", _shift((256, 828, 194, 32), dx)),
                ],
                "left",
            ),
            _stat(f"advance-{s}", slot, "to_advance", _shift((24, 888, 449, 64), dx), "center"),
        ]  # fmt: skip
    return _definition(4, [], elements)


# ---------------------------------------------------------------- 1 vs 1, broadcast styles


def _both(side: Callable[[int], list[Element]]) -> list[Element]:
    """The left half for slot 0 and its mirror image for slot 1."""
    return [*side(0), *_flip(side(1))]


def _flip(elements: list[Element]) -> list[Element]:
    """Mirror elements on the stage: boxes and text alignment."""
    swap = {"left": "right", "right": "left"}
    out = []
    for el in elements:
        x, y, w, h = _mirror((el["x"], el["y"], el["w"], el["h"]))
        el = {**el, "x": x, "y": y, "w": w, "h": h}
        if (align := (el.get("props") or {}).get("align")) in swap:
            el["props"] = {**el["props"], "align": swap[align]}
        out.append(el)
    return out


def _cells(slot: int, *cells: tuple[str, Box]) -> list[Element]:
    return [_stat(f"{f.replace('_', '')}-s{slot}", slot, f, box, "center") for f, box in cells]


def one_vs_one_arena() -> dict[str, Any]:
    """Boards meet in the middle, cameras outside, tug of war on top."""

    def side(n: int) -> list[Element]:
        return [
            _el(f"tag-s{n}", "nametag", (40, 16, 464, 112), slot=n),
            _el(f"cam-s{n}", "camera", (40, 144, 464, 520), slot=n),
            *_cells(
                n,
                ("lines", (40, 680, 146, 100)), ("level", (199, 680, 146, 100)),
                ("trt", (358, 680, 146, 100)),
                ("drought", (40, 796, 146, 100)), ("pace", (199, 796, 305, 100)),
            ),
            _el(f"next-s{n}", "next", (40, 912, 464, 128), slot=n),
            _stat(f"score-s{n}", n, "score", (520, 16, 328, 104), "center", highlight=True),
            _el(f"board-s{n}", "board", (520, 212, 432, 832), slot=n),
        ]  # fmt: skip

    return _definition(2, [[0, 1]], [
        *_both(side),
        _el("round", "round", (864, 24, 192, 88), pair=0, chars=8),
        _el("lead", "lead_bar", (520, 134, 880, 64), pair=0),
    ])  # fmt: skip


def one_vs_one_wm() -> dict[str, Any]:
    """Championship look: boards side by side, scores in the middle, cameras below."""

    def side(n: int) -> list[Element]:
        return [
            _el(f"next-s{n}", "next", (32, 32, 312, 140), slot=n),
            *_cells(
                n,
                ("lines", (32, 188, 148, 104)), ("level", (196, 188, 148, 104)),
                ("trt", (32, 308, 148, 104)), ("drought", (196, 308, 148, 104)),
                ("burn", (32, 428, 148, 104)), ("pieces", (196, 428, 148, 104)),
                ("pace", (32, 548, 312, 108)), ("gap", (32, 672, 312, 112)),
            ),
            _el(f"board-s{n}", "board", (358, 32, 388, 752), slot=n),
            _el(f"tag-s{n}", "nametag", (32, 800, 312, 260), slot=n),
            _el(f"cam-s{n}", "camera", (358, 800, 388, 260), slot=n),
        ]  # fmt: skip

    return _definition(2, [[0, 1]], [
        *_both(side),
        _el("title", "title", (760, 32, 400, 60)),
        _el("round", "round", (760, 104, 400, 52), pair=0),
        _stat("score-s0", 0, "score", (760, 172, 400, 132), "left", highlight=True),
        _stat("score-s1", 1, "score", (760, 316, 400, 132), "right", highlight=True),
        _el("lead", "lead_bar", (760, 464, 400, 72), pair=0),
        _el("versus", "versus", (760, 552, 400, 300), pair=0),
        _el("graph", "diff_graph", (760, 868, 400, 192), pair=0),
    ])  # fmt: skip


def one_vs_one_wm_cam() -> dict[str, Any]:
    """Championship look with tall cameras at the edges."""

    def side(n: int) -> list[Element]:
        return [
            _el(f"tag-s{n}", "nametag", (24, 16, 758, 104), slot=n),
            _el(f"cam-s{n}", "camera", (24, 136, 360, 752), slot=n),
            _el(f"board-s{n}", "board", (394, 136, 388, 752), slot=n),
            *_cells(
                n,
                ("lines", (24, 904, 172, 152)), ("level", (212, 904, 172, 152)),
                ("trt", (394, 904, 186, 152)), ("drought", (596, 904, 186, 152)),
            ),
            _el(f"next-s{n}", "next", (796, 912, 156, 144), slot=n),
        ]  # fmt: skip

    return _definition(2, [[0, 1]], [
        *_both(side),
        _el("round", "round", (796, 16, 328, 104), pair=0),
        _stat("score-s0", 0, "score", (796, 136, 328, 132), "left", highlight=True),
        _stat("score-s1", 1, "score", (796, 280, 328, 132), "right", highlight=True),
        _el("lead", "lead_bar", (796, 428, 328, 72), pair=0),
        _el("versus", "versus", (796, 516, 328, 380), pair=0),
    ])  # fmt: skip


def one_vs_one_wm_clean() -> dict[str, Any]:
    """Championship look without cameras: larger boards, every value."""

    def side(n: int) -> list[Element]:
        return [
            _el(f"tag-s{n}", "nametag", (24, 16, 764, 116), slot=n),
            _stat(f"score-s{n}", n, "score", (24, 148, 296, 136), "center", highlight=True),
            _el(f"next-s{n}", "next", (24, 300, 296, 140), slot=n),
            *_cells(
                n,
                ("lines", (24, 456, 140, 112)), ("level", (180, 456, 140, 112)),
                ("trt", (24, 584, 140, 112)), ("drought", (180, 584, 140, 112)),
                ("burn", (24, 712, 140, 112)), ("pieces", (180, 712, 140, 112)),
                ("pace", (24, 840, 296, 104)), ("gap", (24, 960, 296, 104)),
            ),
            _el(f"board-s{n}", "board", (332, 148, 456, 916), slot=n),
        ]  # fmt: skip

    return _definition(2, [[0, 1]], [
        *_both(side),
        _el("title", "title", (800, 16, 320, 56)),
        _el("round", "round", (800, 80, 320, 52), pair=0),
        _el("lead", "lead_bar", (800, 148, 320, 72), pair=0),
        _el("versus", "versus", (800, 236, 320, 460), pair=0),
        _el("graph", "diff_graph", (800, 712, 320, 352), pair=0),
    ])  # fmt: skip


def one_vs_one_big_cam() -> dict[str, Any]:
    """The two players fill the picture, boards at the edges."""

    def side(n: int) -> list[Element]:
        return [
            _el(f"cam-s{n}", "camera", (0, 0, 960, 1080), slot=n, framed=False),
            _el(f"board-s{n}", "board", (24, 24, 304, 584), slot=n),
            _el(f"next-s{n}", "next", (24, 620, 304, 120), slot=n),
            *_cells(n, ("lines", (24, 752, 146, 104)), ("level", (182, 752, 146, 104))),
            _el(f"tag-s{n}", "nametag", (24, 872, 440, 184), slot=n),
            _stat(f"score-s{n}", n, "score", (480, 872, 464, 184), "center", highlight=True),
        ]

    return _definition(2, [[0, 1]], [
        *_both(side),
        _el("lead", "lead_bar", (560, 24, 800, 80), pair=0),
        _el("round", "round", (840, 116, 240, 60), pair=0),
    ])  # fmt: skip


def _lower_third(boards: bool) -> dict[str, Any]:
    def side(n: int) -> list[Element]:
        out = [
            _el(f"name-s{n}", "name", (64, 900, 440, 64), slot=n, align="left", frame="none"),
            _el(f"hearts-s{n}", "hearts", (68, 968, 436, 52), slot=n, align="left"),
            _stat(f"score-s{n}", n, "score", (512, 900, 328, 128), "center",
                  frame="none", highlight=True),
        ]  # fmt: skip
        if boards:
            out += [
                _el(f"board-s{n}", "board", (40, 488, 200, 384), slot=n),
                _el(f"next-s{n}", "next", (248, 780, 128, 92), slot=n),
                *_cells(n, ("lines", (248, 588, 128, 88)), ("level", (248, 684, 128, 88))),
            ]
        return out

    return _definition(2, [[0, 1]], [
        _el("bar", "frame", (40, 884, 1840, 160)),
        *_both(side),
        _el("round", "round", (848, 900, 224, 48), pair=0, frame="none"),
        _el("lead", "lead_bar", (848, 956, 224, 72), pair=0),
    ])  # fmt: skip


def one_vs_one_lower() -> dict[str, Any]:
    """A bar at the bottom over a full-screen camera."""
    return _lower_third(False)


def one_vs_one_lower_boards() -> dict[str, Any]:
    """The bar with both playfields small in the corners."""
    return _lower_third(True)


# ---------------------------------------------------------------- one player and the opponent
#
# Slot 0 is the player, slot 1 the opponent: made for player views (scenes
# that follow a main scene), also usable with two stations of its own. The
# left variant puts the board to the right, like the left quadrant of 2x1v1_cam.

_VS = "VS"


def player_duel() -> dict[str, Any]:
    """Large camera and board, everything about the opponent in a strip."""
    return _definition(2, [[0, 1]], [
        _el("tag", "nametag", (40, 40, 1000, 120), slot=0, show_round=True),
        _el("cam", "camera", (40, 176, 1000, 584), slot=0),
        _stat("score", 0, "score", (1056, 40, 336, 136), "center", highlight=True),
        *_cells(
            0,
            ("lines", (1056, 192, 160, 104)), ("level", (1232, 192, 160, 104)),
            ("trt", (1056, 312, 160, 104)), ("drought", (1232, 312, 160, 104)),
            ("pace", (1056, 432, 336, 104)),
        ),
        _el("next", "next", (1056, 552, 336, 208), slot=0),
        _el("board", "board", (1408, 40, 472, 1000), slot=0),
        _el("opp-frame", "frame", (40, 776, 1352, 264), tone="b"),
        _el("opp-board", "board", (60, 790, 128, 236), slot=1),
        _el("opp-vs", "text", (212, 800, 160, 32), text=_VS, size=24, align="left"),
        _el("opp-station", "name", (380, 794, 344, 40), slot=1, show="station", chars=10, align="left", frame="none"),
        _el("opp-name", "name", (208, 838, 516, 76), slot=1, align="left", frame="none"),
        _el("opp-hearts", "hearts", (212, 930, 512, 72), slot=1, align="left"),
        _stat("opp-score", 1, "score", (740, 794, 372, 116), "center", frame="none", highlight=True),
        _stat("gap", 0, "gap", (1120, 794, 256, 64), "center", frame="none", show_label=False),
        _stat("tetrises", 0, "tetris_gap", (1120, 858, 256, 52), "center", frame="none", show_label=False),
        _el("lead", "lead_bar", (740, 930, 632, 80), pair=0),
    ])  # fmt: skip


def player_board() -> dict[str, Any]:
    """The player's board in the centre, the opponent's small beside it."""
    return _definition(2, [[0, 1]], [
        _el("cam", "camera", (40, 40, 640, 360), slot=0),
        _el("tag", "nametag", (40, 416, 640, 120), slot=0, show_round=True),
        _stat("score", 0, "score", (40, 552, 640, 152), "center", highlight=True),
        *_cells(
            0,
            ("lines", (40, 720, 202, 104)), ("level", (259, 720, 202, 104)), ("trt", (478, 720, 202, 104)),
            ("drought", (40, 840, 202, 104)), ("burn", (259, 840, 202, 104)), ("pieces", (478, 840, 202, 104)),
        ),
        _el("lead", "lead_bar", (40, 960, 640, 80), pair=0),
        _el("board", "board", (700, 40, 520, 1000), slot=0),
        _el("next", "next", (1240, 40, 312, 160), slot=0),
        _stat("pace", 0, "pace", (1568, 40, 312, 160), "center"),
        _el("opp-frame", "frame", (1240, 216, 640, 824), tone="b"),
        _el("opp-vs", "text", (1268, 240, 160, 32), text=_VS, size=24, align="left"),
        _el("opp-station", "name", (1436, 234, 420, 40), slot=1, show="station", chars=10, align="left", frame="none"),
        _el("opp-name", "name", (1264, 282, 592, 80), slot=1, align="left", frame="none"),
        _el("opp-hearts", "hearts", (1268, 374, 588, 64), slot=1, align="left"),
        _el("opp-board", "board", (1264, 456, 288, 560), slot=1),
        _stat("opp-score", 1, "score", (1568, 456, 288, 116), "center", highlight=True),
        _stat("opp-lines", 1, "lines", (1568, 588, 136, 100), "center"),
        _stat("opp-level", 1, "level", (1720, 588, 136, 100), "center"),
        _stat("gap", 0, "gap", (1568, 704, 288, 116), "center"),
        _stat("tetrises", 0, "tetris_gap", (1568, 836, 288, 100), "center"),
    ])  # fmt: skip


def player_cam() -> dict[str, Any]:
    """The camera fills the picture; board in a column, opponent in the corner."""
    return _definition(2, [[0, 1]], [
        _el("cam", "camera", (0, 0, 1920, 1080), slot=0, framed=False),
        _stat("score", 0, "score", (1552, 40, 328, 128), "center", highlight=True),
        _el("board", "board", (1552, 184, 328, 632), slot=0),
        *_cells(0, ("lines", (1552, 828, 156, 96)), ("level", (1724, 828, 156, 96))),
        _el("next", "next", (1552, 936, 328, 104), slot=0),
        _el("tag", "nametag", (40, 904, 640, 136), slot=0, show_round=True),
        _el("lead", "lead_bar", (704, 960, 824, 80), pair=0),
        _el("opp-frame", "frame", (40, 40, 560, 320), tone="b"),
        _el("opp-board", "board", (58, 56, 156, 288), slot=1),
        _el("opp-vs", "text", (232, 64, 90, 20), text=_VS, size=16, align="left"),
        _el("opp-station", "name", (324, 58, 256, 32), slot=1, show="station", chars=10, align="left", frame="none"),
        _el("opp-name", "name", (228, 92, 356, 60), slot=1, align="left", frame="none"),
        _el("opp-hearts", "hearts", (232, 158, 352, 48), slot=1, align="left"),
        _stat("opp-score", 1, "score", (228, 212, 356, 60), "left", frame="none", show_label=False, highlight=True),
        _stat("gap", 0, "gap", (228, 276, 356, 60), "left", frame="none", show_label=False),
    ])  # fmt: skip


def player_lower() -> dict[str, Any]:
    """A bar at the bottom: the player, the lead, the opponent."""
    return _definition(2, [[0, 1]], [
        _el("cam", "camera", (0, 0, 1920, 1080), slot=0, framed=False),
        _el("bar", "frame", (40, 868, 1840, 176)),
        _el("name", "name", (64, 884, 440, 72), slot=0, align="left", frame="none"),
        _el("hearts", "hearts", (68, 966, 436, 56), slot=0, align="left"),
        _stat("score", 0, "score", (512, 884, 360, 140), "center", frame="none", highlight=True),
        _stat("lines", 0, "lines", (880, 884, 120, 68), "center", frame="none"),
        _stat("level", 0, "level", (1008, 884, 120, 68), "center", frame="none"),
        _stat("trt", 0, "trt", (880, 956, 120, 68), "center", frame="none"),
        _stat("drought", 0, "drought", (1008, 956, 120, 68), "center", frame="none"),
        _el("lead", "lead_bar", (1144, 892, 264, 128), pair=0),
        _el("opp-vs", "text", (1428, 890, 96, 20), text=_VS, size=16, align="left"),
        _el("opp-station", "name", (1524, 884, 332, 32), slot=1, show="station", chars=10, align="left", frame="none"),
        _el("opp-name", "name", (1424, 918, 432, 52), slot=1, align="left", frame="none"),
        _stat("opp-score", 1, "score", (1424, 974, 250, 52), "left", frame="none", show_label=False, highlight=True),
        _el("opp-hearts", "hearts", (1682, 978, 174, 44), slot=1, align="right"),
    ])  # fmt: skip


def _right(build: Callable[[], dict[str, Any]]) -> Callable[[], dict[str, Any]]:
    """The variant for the player on the right."""

    def mirrored() -> dict[str, Any]:
        definition = build()
        elements = _flip(definition["elements"])
        for el in elements:
            if el["type"] == "lead_bar":
                el["props"] = {**(el.get("props") or {}), "flip": True}
        return {**definition, "elements": elements}

    return mirrored


def _player_views() -> tuple[Template, ...]:
    kinds = (
        ("duel", "Duell", "Duel", player_duel,
         "Große Kamera und Spielfeld, Gegner mit Mini-Spielfeld in einer Leiste.",
         "Large camera and board, the opponent with a small board in a strip."),
        ("board", "Spielfeld groß", "Large board", player_board,
         "Spielfeld in der Mitte, alle Werte, Gegner mit eigenem Spielfeld daneben.",
         "Board in the centre, all stats, the opponent with a board beside it."),
        ("cam", "Kamera groß", "Large camera", player_cam,
         "Kamera im ganzen Bild, Spielfeld am Rand, Gegner klein in der Ecke.",
         "Camera fills the picture, board at the edge, opponent in the corner."),
        ("lower", "Bauchbinde", "Lower third", player_lower,
         "Nur eine Leiste unten über dem Kamerabild: Spieler, Abstand, Gegner.",
         "Just a bar at the bottom over the camera: player, lead, opponent."),
    )  # fmt: skip
    out = []
    for key, de, en, build, text_de, text_en in kinds:
        for side, side_de, side_en in (("left", "links", "left"), ("right", "rechts", "right")):
            out.append(
                Template(
                    f"player_{key}_{side}", f"{de} ({side_de})", f"{en} ({side_en})",
                    text_de, text_en, build if side == "left" else _right(build),
                    players=1, featured=key == "duel", perspective="player", side=side,
                )
            )  # fmt: skip
    return tuple(out)


def for_side(template_id: str, side: str) -> str:
    """The left or right variant of a player-view template."""
    return f"{template_id.rsplit('_', 1)[0]}_{side}"


# ---------------------------------------------------------------- catalogue

TEMPLATES: tuple[Template, ...] = (
    # 4 players
    Template(
        "2x1v1_cam", "4 Spieler: 2 × 1 gegen 1 (Viertel)", "4 players: 2 × 1 vs 1 (quadrants)",
        "Ein Viertel pro Spieler mit Kamera, Werten und Spielfeld; oben Slot 1 gegen 2, unten 3 gegen 4.",
        "A quadrant per player with camera, stats and board; top slot 1 vs 2, bottom 3 vs 4.",
        two_by_one_vs_one_cam, builtin="2x1v1_cam", players=4, featured=True,
    ),
    Template(
        "4p_quad", "4 Spieler: alle gegen alle (Viertel)", "4 players: everyone vs everyone (quadrants)",
        "Ein Viertel pro Spieler mit Kamera, ohne Paare; Rangliste in der Mitte, Modi wie Top 2 weiter.",
        "A quadrant per player with camera, no pairs; ranking in the middle, modes like top 2 advance.",
        four_players_quadrants, players=4, featured=True,
    ),
    Template(
        "4p", "4 Spieler: Spalten", "4 players: columns",
        "Vier Spalten ohne Paare: Spielfeld und Werte je Spieler, Rangliste unten.",
        "Four columns without pairs: board and stats per player, ranking at the bottom.",
        four_players, builtin="4p", players=4,
    ),
    Template(
        "2x1v1", "4 Spieler: 2 × 1 gegen 1", "4 players: 2 × 1 vs 1",
        "Zwei Paarungen nebeneinander, ohne Kameras.",
        "Two matches side by side, without cameras.",
        two_by_one_vs_one, builtin="2x1v1", players=4,
    ),
    # 2 players
    Template(
        "1v1", "2 Spieler: 1 gegen 1", "2 players: 1 vs 1",
        "Spielfelder außen, Werte innen, Differenz und Verlauf in der Mitte.",
        "Boards outside, stats inside, difference and graph in the middle.",
        one_vs_one, builtin="1v1", players=2, featured=True,
    ),
    Template(
        "1v1_cam", "2 Spieler: 1 gegen 1 mit Kameras", "2 players: 1 vs 1 with cameras",
        "Kamera | Werte | Spielfeld ‖ Spielfeld | Werte | Kamera, Differenz und Verlauf unten.",
        "Camera | stats | board ‖ board | stats | camera, difference and graph below.",
        one_vs_one_cam, builtin="1v1_cam", players=2,
    ),
    Template(
        "1v1_arena", "Arena", "Arena",
        "Spielfelder in der Mitte, Kameras außen, oben der Tauzieh-Balken.",
        "Boards in the middle, cameras outside, tug of war on top.",
        one_vs_one_arena, players=2, featured=True,
    ),
    Template(
        "1v1_wm", "WM klassisch", "Championship classic",
        "Spielfelder nebeneinander, große Scores in der Mitte, Kameras unten.",
        "Boards side by side, large scores in the middle, cameras below.",
        one_vs_one_wm, players=2, featured=True,
    ),
    Template(
        "1v1_wm_cam", "WM mit Kameras außen", "Championship, cameras outside",
        "Wie WM klassisch, mit hohen Kameras an den Rändern.",
        "Like the classic one, with tall cameras at the edges.",
        one_vs_one_wm_cam, players=2,
    ),
    Template(
        "1v1_wm_clean", "WM ohne Kameras", "Championship without cameras",
        "Größere Spielfelder und alle Werte.",
        "Larger boards and all stats.",
        one_vs_one_wm_clean, players=2,
    ),
    Template(
        "1v1_big_cam", "Kamera groß", "Large cameras",
        "Zwei Spielerkameras füllen das Bild, Spielfelder an den Rändern.",
        "Two player cameras fill the picture, boards at the edges.",
        one_vs_one_big_cam, players=2,
    ),
    Template(
        "1v1_lower", "Bauchbinde", "Lower third",
        "Leiste unten mit Namen, Herzen, Scores und Abstand.",
        "Bar at the bottom with names, hearts, scores and the lead.",
        one_vs_one_lower, players=2,
    ),
    Template(
        "1v1_lower_boards", "Bauchbinde mit Spielfeldern", "Lower third with boards",
        "Die Leiste, dazu beide Spielfelder klein in den Ecken.",
        "The bar plus both boards small in the corners.",
        one_vs_one_lower_boards, players=2,
    ),
    # 1 player with the opponent
    *_player_views(),
    # 1 player
    Template(
        "single", "Einzelspieler", "Single player",
        "Kamerafläche links, großes Spielfeld und alle Werte rechts.",
        "Camera space on the left, large board and all stats on the right.",
        single, builtin="single", players=1, featured=True,
    ),
    Template(
        "single_cam", "Einzelspieler mit Kamera", "Single player with camera",
        "Große Kamera mit Namen links, Spielfeld und jeder Wert einzeln rechts.",
        "Large camera with name on the left, board and every value on the right.",
        single_cam, players=1,
    ),
    Template(
        "single_compact", "Einzelspieler kompakt", "Single player compact",
        "Schmale Leiste rechts mit Werten und Spielfeld, z. B. neben der Kamera.",
        "Narrow strip on the right with stats and board, e.g. next to the camera.",
        single_compact, builtin="single_compact", players=1,
    ),
)  # fmt: skip

BY_ID = {t.id: t for t in TEMPLATES}
BY_BUILTIN = {t.builtin: t for t in TEMPLATES if t.builtin}

# settings.show of a built-in layout -> element types/fields it hides when the
# scene is adapted (so the adapted scene looks the same).
SHOW_HIDES: dict[str, tuple[str, ...]] = {
    "header": ("title", "round"),
    "diff_graph": ("diff_graph",),
    "versus": ("versus",),
    "pace": ("stat:pace",),
    "burn": ("stat:burn",),
    "hearts": ("hearts",),
    "next": ("next",),
}


def apply_show(definition: dict[str, Any], show: dict[str, bool]) -> dict[str, Any]:
    """Hide the elements a built-in scene switched off (``settings.show``)."""
    off = {kind for key, kinds in SHOW_HIDES.items() if show.get(key) is False for kind in kinds}
    if not off:
        return definition
    for el in definition["elements"]:
        field = (el.get("props") or {}).get("field")
        if el["type"] in off or (el["type"] == "stat" and f"stat:{field}" in off):
            el["hidden"] = True
    return definition
