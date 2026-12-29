"""Deterministic barrier-grid rendering in a shared physical coordinate system.

The barrier stays still; the printed insert moves to the right.  White is the
paper background, and barrier_mask() uses 255 for opaque black material.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import numpy as np
from PIL import Image, ImageOps

from .sleeve import ExistingSleeve, Sleeve, existing_face, sleeve_pieces


def _positive(value: object, name: str, *, zero: bool = False) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(number) or (number < 0 if zero else number <= 0):
        raise ValueError(f"{name} must be {'non-negative' if zero else 'positive'} and finite")
    return number


def _ceil(value: float) -> int:
    # Avoid an additional sample caused solely by binary floating-point noise.
    return int(math.ceil(value - 1e-10))


@dataclass(frozen=True)
class Profile:
    name: str
    insert_width_mm: float
    insert_height_mm: float
    window_mm: tuple[float, float, float, float]
    frame_count: int
    slit_width_mm: float
    target_dpi: float = 600.0
    pull_direction: str = "right"
    max_pull_mm: float = 0.0
    sleeve: Sleeve | ExistingSleeve | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        for field in ("insert_width_mm", "insert_height_mm", "slit_width_mm", "target_dpi"):
            object.__setattr__(self, field, _positive(getattr(self, field), field))
        object.__setattr__(self, "max_pull_mm", _positive(self.max_pull_mm, "max_pull_mm", zero=True))
        if isinstance(self.frame_count, bool) or not isinstance(self.frame_count, int):
            raise ValueError("frame_count must be an integer")
        if not 2 <= self.frame_count <= 12:
            raise ValueError("frame_count must be between 2 and 12")
        if self.pull_direction != "right":
            raise ValueError("This prototype supports only pull_direction='right'")
        if len(self.window_mm) != 4:
            raise ValueError("window_mm must be [x, y, width, height] in millimetres")
        x, y, w, h = (
            _positive(value, f"window_mm[{index}]", zero=index < 2)
            for index, value in enumerate(self.window_mm)
        )
        object.__setattr__(self, "window_mm", (x, y, w, h))
        if x + w > self.insert_width_mm + 1e-9 or y + h > self.insert_height_mm + 1e-9:
            raise ValueError("window_mm must lie inside the physical insert")
        if self.max_pull_mm > x + 1e-9:
            raise ValueError("window x must be >= max_pull_mm so paper remains behind the window")
        if self.max_pull_mm > self.insert_width_mm:
            raise ValueError("max_pull_mm cannot exceed the insert width")
        if self.period_mm > w:
            raise ValueError("The viewing window must span at least one barrier period")
        width, height = self.canvas_px
        if width * height > 64_000_000:
            raise ValueError("Raster exceeds 64 million pixels; reduce target_dpi or insert size")
        x0, y0, x1, y1 = self.window_box_px
        if x1 <= x0 or y1 <= y0:
            raise ValueError("The viewing window is smaller than a raster sample")
        if isinstance(self.sleeve, ExistingSleeve):
            existing_face(self)
        elif self.sleeve is not None:
            sleeve_pieces(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "Profile":
        required = (
            "name", "insert_width_mm", "insert_height_mm", "window_mm",
            "frame_count", "slit_width_mm",
        )
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError("Missing profile fields: " + ", ".join(missing))
        sleeve = None
        if data.get("existing_sleeve") is not None:
            if data.get("sleeve") is not None:
                raise ValueError("Choose either an existing sleeve or a printable sleeve")
            sleeve = ExistingSleeve(**data["existing_sleeve"])
        elif data.get("sleeve") is not None:
            sleeve = Sleeve(**data["sleeve"])
        return cls(
            name=data["name"],
            insert_width_mm=data["insert_width_mm"],
            insert_height_mm=data["insert_height_mm"],
            window_mm=tuple(data["window_mm"]),
            frame_count=data["frame_count"],
            slit_width_mm=data["slit_width_mm"],
            target_dpi=data.get("target_dpi", 600),
            pull_direction=data.get("pull_direction", "right"),
            max_pull_mm=data.get("max_pull_mm", 0),
            sleeve=sleeve,
        )

    @property
    def strip_px(self) -> int:
        return max(1, _ceil(self.slit_width_mm * self.target_dpi / 25.4))

    @property
    def pixel_mm(self) -> float:
        return self.slit_width_mm / self.strip_px

    @property
    def effective_dpi(self) -> float:
        return 25.4 / self.pixel_mm

    @property
    def period_px(self) -> int:
        return self.frame_count * self.strip_px

    @property
    def period_mm(self) -> float:
        return self.frame_count * self.slit_width_mm

    @property
    def grid_origin_mm(self) -> float:
        return self.sleeve.grid_origin_mm if self.sleeve is not None else 0.0

    def strip_indices(self):
        # Classify the physical centre of each print sample relative to the
        # first clear edge, including the part of the insert left of that edge.
        offset_px = self.grid_origin_mm / self.pixel_mm
        return np.floor((np.arange(self.canvas_px[0]) + .5 - offset_px) / self.strip_px).astype(int)

    def slits_mm(self):
        """Clear intervals, clipped to the window without resetting the global phase."""
        x, _, width, _ = self.window_mm
        end = x + width
        origin = self.grid_origin_mm
        for i in range(math.floor((x-origin)/self.period_mm), math.ceil((end-origin)/self.period_mm)):
            start = origin + i * self.period_mm
            left, right = max(x, start), min(end, start + self.slit_width_mm)
            if right - left > 1e-9:
                yield left, right - left

    @property
    def canvas_px(self) -> tuple[int, int]:
        return (_ceil(self.insert_width_mm / self.pixel_mm), _ceil(self.insert_height_mm / self.pixel_mm))

    @property
    def window_box_px(self) -> tuple[int, int, int, int]:
        x, y, w, h = self.window_mm
        return tuple(int(round(value / self.pixel_mm)) for value in (x, y, x + w, y + h))

    def to_dict(self) -> dict[str, object]:
        data = {
            "name": self.name,
            "insert_width_mm": self.insert_width_mm,
            "insert_height_mm": self.insert_height_mm,
            "window_mm": list(self.window_mm),
            "frame_count": self.frame_count,
            "slit_width_mm": self.slit_width_mm,
            "target_dpi": self.target_dpi,
            "pull_direction": self.pull_direction,
            "max_pull_mm": self.max_pull_mm,
        }
        if self.sleeve is not None:
            key = "existing_sleeve" if isinstance(self.sleeve, ExistingSleeve) else "sleeve"
            data[key] = asdict(self.sleeve)
        return data


def _load(image: str | Path | Image.Image) -> Image.Image:
    if isinstance(image, Image.Image):
        return ImageOps.exif_transpose(image).convert("RGBA")
    with Image.open(image) as source:
        return ImageOps.exif_transpose(source).convert("RGBA")


def _flatten(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    return Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")


def union_alpha_bbox(frames: Sequence[Image.Image]) -> tuple[int, int, int, int] | None:
    """Return one common alpha bounding box without moving or cropping frames.

    Fully transparent input returns None. Images without alpha are opaque.
    Cropping for artwork preparation is separate from the insert's trim contour.
    """
    if not frames:
        raise ValueError("At least one frame is required")
    if any(frame.size != frames[0].size for frame in frames):
        raise ValueError("All frames must have the same source canvas size")
    boxes = [frame.convert("RGBA").getchannel("A").getbbox() for frame in frames]
    boxes = [box for box in boxes if box is not None]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def normalize_frames(
    paths: Iterable[str | Path | Image.Image],
    profile: Profile,
    placement_mm: Sequence[float] | None = None,
) -> list[Image.Image]:
    """Contain every source frame with exactly the same transform.

    Source canvases must have identical dimensions. No per-frame content cropping
    is performed. Transparency is composited onto white paper. The optional
    placement is a shared [x, y, width, height] box, in insert coordinates.
    """
    sources = [_load(path) for path in paths]
    if len(sources) != profile.frame_count:
        raise ValueError(f"Expected {profile.frame_count} frames, received {len(sources)}")
    return _place_art(sources, profile, placement_mm)


def normalize_insert(path, profile: Profile) -> Image.Image:
    """Place one flat print on the exact same millimetre canvas as encoded art."""
    return _place_art([_load(path)], profile, None)[0]


def _place_art(sources, profile, placement_mm):
    if any(source.size != sources[0].size for source in sources):
        raise ValueError("All frames must have the same source canvas size; do not crop them independently")
    if placement_mm is None:
        placement_mm = (0, 0, profile.insert_width_mm, profile.insert_height_mm)
    if len(placement_mm) != 4:
        raise ValueError("placement_mm must be [x, y, width, height]")
    x, y, w, h = (_positive(v, f"placement_mm[{i}]", zero=i < 2) for i, v in enumerate(placement_mm))
    if x + w > profile.insert_width_mm + 1e-9 or y + h > profile.insert_height_mm + 1e-9:
        raise ValueError("placement_mm must lie inside the physical insert")
    x0, y0, x1, y1 = (int(round(v / profile.pixel_mm)) for v in (x, y, x + w, y + h))
    box_w, box_h = x1 - x0, y1 - y0
    if box_w < 1 or box_h < 1:
        raise ValueError("placement_mm is smaller than a raster sample")
    source_w, source_h = sources[0].size
    scale = min(box_w / source_w, box_h / source_h)
    target = (max(1, int(round(source_w * scale))), max(1, int(round(source_h * scale))))
    origin = (x0 + (box_w - target[0]) // 2, y0 + (box_h - target[1]) // 2)
    normalized = []
    for source in sources:
        canvas = Image.new("RGBA", profile.canvas_px, "white")
        resized = source.resize(target, Image.Resampling.LANCZOS)
        canvas.alpha_composite(resized, origin)
        normalized.append(canvas.convert("RGB"))
    return normalized


def interlace(frames: Sequence[Image.Image], profile: Profile) -> Image.Image:
    """Interleave from the fixed grille's first clear edge for a right-moving insert."""
    if len(frames) != profile.frame_count:
        raise ValueError(f"Expected {profile.frame_count} normalized frames")
    if any(frame.size != profile.canvas_px for frame in frames):
        raise ValueError(f"Normalized frame size must be {profile.canvas_px}")
    width, height = profile.canvas_px
    selected = (-profile.strip_indices()) % profile.frame_count
    result = np.empty((height, width, 3), dtype=np.uint8)
    for index, frame in enumerate(frames):
        pixels = np.asarray(_flatten(frame))
        columns = selected == index
        result[:, columns, :] = pixels[:, columns, :]
    return Image.fromarray(result)


def barrier_mask(profile: Profile) -> Image.Image:
    """Return L mask: 255 opaque black, 0 slit; outside window is opaque.

    The viewing window clips the pattern anchored at profile.grid_origin_mm.
    """
    width, height = profile.canvas_px
    opaque = (profile.strip_indices() % profile.frame_count != 0).astype(np.uint8) * 255
    mask = np.full((height, width), 255, dtype=np.uint8)
    x0, y0, x1, y1 = profile.window_box_px
    mask[y0:y1, x0:x1] = opaque[x0:x1]
    return Image.fromarray(mask)


def prepare_front(image: Image.Image, profile: Profile) -> Image.Image:
    """Flatten front artwork to white, then cut exactly the profile window.

    Input alpha is artwork transparency, never an alternative cut contour.
    Artwork must already use the compiled canvas; resizing is an explicit
    preparation operation, since implicit scaling can move registration marks.
    """
    if not isinstance(image, Image.Image) or image.size != profile.canvas_px:
        raise ValueError(f"Front artwork must have compiled canvas size {profile.canvas_px}")
    prepared = _flatten(image).convert("RGBA")
    alpha = Image.new("L", profile.canvas_px, 255)
    alpha.paste(0, profile.window_box_px)
    prepared.putalpha(alpha)
    return prepared


def simulate(
    interlaced: Image.Image,
    profile: Profile,
    pull_mm: float,
    front: Image.Image | None = None,
) -> Image.Image:
    """Move encoded paper, then apply the fixed barrier and viewing window.

    Unlike playing the original frames, moving paper also translates the image.
    Subpixel positions use bilinear sampling; aligned strip positions are exact.
    The barrier is opaque outside the window. An optional full-canvas front is
    alpha-composited last; use prepare_front() for its physical cut contour.
    The physical prototype still needs an actual print calibration.
    """
    pull = _positive(pull_mm, "pull_mm", zero=True)
    if pull > profile.max_pull_mm + 1e-9:
        raise ValueError(f"pull_mm exceeds this profile's {profile.max_pull_mm:g} mm travel")
    if interlaced.size != profile.canvas_px:
        raise ValueError(f"Interlaced image must have size {profile.canvas_px}")
    if front is not None and front.size != profile.canvas_px:
        raise ValueError("Front and insert must share the same canvas")
    shift_px = pull / profile.pixel_mm
    if abs(shift_px - round(shift_px)) < 1e-9:
        shift_px = round(shift_px)
    shifted = _flatten(interlaced).transform(
        profile.canvas_px,
        Image.Transform.AFFINE,
        (1, 0, -shift_px, 0, 1, 0),
        resample=Image.Resampling.BILINEAR,
        fillcolor="white",
    )
    bar_color = profile.sleeve.color if profile.sleeve else "black"
    obscured = Image.composite(Image.new("RGB", profile.canvas_px, bar_color), shifted, barrier_mask(profile))
    result = obscured
    if front is not None:
        result = Image.alpha_composite(result.convert("RGBA"), front.convert("RGBA")).convert("RGB")
    return result
