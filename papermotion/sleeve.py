"""Millimetre dielines, viewed from the printed side, with y increasing downwards."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .core import Profile


@dataclass(frozen=True)
class ExistingSleeve:
    """Observed face and first slit. Only the paper inserted into it is fabricated."""
    width_mm: float
    height_mm: float
    grid_origin_mm: float
    color: str

    def __post_init__(self):
        for name in ("width_mm", "height_mm", "grid_origin_mm"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value < 0 or (name != "grid_origin_mm" and value == 0)):
                raise ValueError(f"Invalid existing_sleeve.{name}")
        if not 0 <= self.grid_origin_mm < self.width_mm:
            raise ValueError("The grid origin must lie on the sleeve")
        if not isinstance(self.color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color):
            raise ValueError("existing_sleeve.color must be a six-digit RGB hex color")


@dataclass(frozen=True)
class Sleeve:
    width_mm: float
    height_mm: float
    guide_play_mm: float = 0.6
    fold_gap_mm: float = 0.8
    flap_mm: float = 8.0
    notch_mm: float = 7.0
    color: str = "#c92239"
    grid_origin_mm: float = 0.0

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name not in ("color", "grid_origin_mm") and (isinstance(value, bool) or not isinstance(value, (int, float))
                                    or not math.isfinite(value) or value <= 0):
                raise ValueError(f"sleeve.{name} must be a positive finite number")
        if (type(self.grid_origin_mm) not in (int, float)
                or not 0 <= self.grid_origin_mm < self.width_mm):
            raise ValueError("The grid origin must lie on the sleeve")
        if not isinstance(self.color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color):
            raise ValueError("sleeve.color must be a six-digit RGB hex color")


Rect = tuple[float, float, float, float]
Line = tuple[float, float, float, float]
# M/L/C/Z use the SVG path conventions, shared by the PDF, SVG and preview.
Outline = list[tuple]


@dataclass(frozen=True)
class RevealPanel:
    label: str
    box_mm: Rect

    def pull_range(self, sleeve_width):
        x, _, w, _ = self.box_mm
        return sleeve_width - x - w, sleeve_width - x


def reveal_panels(p: Profile, specs) -> list[RevealPanel]:
    """Register printed pictures that emerge once from behind the solid stock."""
    if not isinstance(p.sleeve, ExistingSleeve) or not isinstance(specs, list) or not specs:
        raise ValueError("edge-sequence requires an existing sleeve and printed panels")
    face = existing_face(p)
    inset = (face.height - p.insert_height_mm) / 2
    panels = []
    for item in specs:
        if not isinstance(item, dict) or not isinstance(item.get("label"), str) or not item["label"].strip():
            raise ValueError("Each printed panel needs a label")
        box = item.get("box_mm")
        if not isinstance(box, list) or len(box) != 4 or not all(type(v) in (int, float) and math.isfinite(v) for v in box):
            raise ValueError("Each box_mm must be a finite rectangle")
        x, y, w, h = box
        if min(x, y) < 0 or min(w, h) <= 0 or x+w > p.insert_width_mm or y+h > p.insert_height_mm:
            raise ValueError("Printed panel must fit the insert")
        if any(x < sx+sw and y+inset < sy+sh and y+h+inset > sy for sx, sy, sw, sh in face.holes):
            raise ValueError("The panel would show through a slit before reaching the sleeve edge")
        panels.append(RevealPanel(item["label"], tuple(box)))
    panels.sort(key=lambda panel: -panel.box_mm[0])
    for earlier, later in zip(panels, panels[1:]):
        if later.box_mm[0]+later.box_mm[2] > earlier.box_mm[0]:
            raise ValueError("Sequential panels must occupy separate intervals along the pull")
    return panels


@dataclass
class Piece:
    width: float
    height: float
    outline: Outline
    holes: list[Rect]
    folds: list[Line]
    glue: list[Rect]


def path_data(outline: Outline) -> str:
    return " ".join(op + " ".join(f"{v:.8f}".rstrip("0").rstrip(".") for v in coords)
                    for op, *coords in outline)


def _notch(right: float, middle: float, r: float) -> Outline:
    # Two cubic quarter-circles form the right-hand thumb opening.
    k = r * 0.55228475
    return [("L", right, middle - r),
            ("C", right-k, middle-r, right-r, middle-k, right-r, middle),
            ("C", right-r, middle+k, right-k, middle+r, right, middle+r)]


def existing_face(p: Profile) -> Piece:
    s = p.sleeve
    if p.insert_width_mm > s.width_mm or p.insert_height_mm > s.height_mm:
        raise ValueError("Insert must fit the existing sleeve")
    w, h = s.width_mm, s.height_mm
    _, wy, _, wh = p.window_mm
    y = (h - p.insert_height_mm) / 2 + wy
    holes = [(x, y, width, wh) for x, width in p.slits_mm()]
    outline = [("M", 0, 0), ("L", w, 0), ("L", w, h), ("L", 0, h), ("Z",)]
    return Piece(w, h, outline, holes, [], [])


def sleeve_pieces(p: Profile) -> tuple[Piece, Piece]:
    """Slotted face and an externally glued, double-scored guide pocket.

    The insert seats against the left fold. The carrier is centred vertically
    on the face. Both pocket panels share the same thumb opening after folding.
    """
    s = p.sleeve
    w, h = s.width_mm, s.height_mm
    iw, ih = p.insert_width_mm, p.insert_height_mm
    channel = ih + s.guide_play_mm
    g, f, r = s.fold_gap_mm, s.flap_mm, s.notch_mm
    if p.max_pull_mm + 1e-9 < (p.frame_count-1) * p.slit_width_mm:
        raise ValueError("Sleeve travel must reach every encoded frame")
    if iw > w or channel > h or w - iw >= r:
        raise ValueError("Insert must fit the sleeve and be reachable through the thumb notch")
    if f <= max(1, g) or 2*f >= min(channel, w) or 2*r >= channel:
        raise ValueError("Pocket flap, fold gap or notch does not fit the sleeve")

    wx, wy, ww, wh = p.window_mm
    face_y = (h - ih) / 2 + wy
    holes = [(x, face_y, width, wh) for x, width in p.slits_mm()]
    face = Piece(w, h, [("M", 0, 0), ("L", w, 0), *_notch(w, h/2, r),
                         ("L", w, h), ("L", 0, h), ("Z",)], holes, [], [])

    # The larger carrier aperture never masks an optical slit. Its solid rim
    # supports the slotted face and provides a separate glue land on the outside.
    relief = 1.5
    ax, ay = wx - relief, (channel - ih) / 2 + wy - relief
    aw, ah = ww + 2*relief, wh + 2*relief
    if min(ax, ay, channel - ay - ah, w - r - ax - aw) < 1:
        raise ValueError("Window needs a solid rim clear of the pocket folds and thumb notch")
    left = top = f + g
    right = left + w
    join = top + channel
    back = join + g
    bottom = back + channel
    # Chamfer the two wrap tabs at their ends so folded corners do not stack.
    bevel = min(2.0, f / 3)
    outline = [
        ("M", left, top), ("L", left, f), ("L", left+bevel, 0),
        ("L", right-bevel, 0), ("L", right, f), ("L", right, top),
        *_notch(right, top + channel/2, r), ("L", right, join),
        *_notch(right, back + channel/2, r), ("L", right, bottom),
        ("L", left, bottom), ("L", left, join), ("L", f, join),
        ("L", 0, join-bevel), ("L", 0, top+bevel), ("L", f, top), ("Z",),
    ]
    folds = [(left, y, right, y) for y in (f, top, join, back)]
    folds += [(x, top, x, join) for x in (f, left)]
    glue = [(left+bevel, bottom-f+1, w-2*bevel, f-1),
            (left, back+bevel, f-1, channel-2*bevel)]
    pocket = Piece(right, bottom, outline, [(left+ax, top+ay, aw, ah)], folds, glue)
    if pocket.width > 194 or pocket.height > 217 or h > 162:
        raise ValueError("Sleeve dielines exceed the available A4 print area at actual size")
    return face, pocket
