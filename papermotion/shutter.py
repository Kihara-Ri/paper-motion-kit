"""Author the four stills that are interlaced and printed on the camera insert."""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from PIL import Image, ImageChops

from . import camera


@dataclass(frozen=True)
class CameraRegistration:
    # Both ellipses are (centre x, centre y, radius x, radius y) in insert mm.
    source_lens: tuple[float, ...]
    lens: tuple[float, ...]

    @classmethod
    def from_spec(cls, p, spec):
        def ellipse(key):
            values = spec.get(key)
            if (not isinstance(values, (list, tuple)) or len(values) != 4 or
                    not all(type(v) in (int, float) and math.isfinite(v) for v in values)):
                raise ValueError(f"{key} must be [cx, cy, rx, ry] in millimetres")
            x, y, rx, ry = values
            if (min(rx, ry) <= 0 or x-rx < 0 or y-ry < 0 or
                    x+rx > p.insert_width_mm or y+ry > p.insert_height_mm):
                raise ValueError(f"{key} must fit on the insert")
            return tuple(values)

        source, lens = ellipse("source_lens_mm"), ellipse("lens_mm")
        x, y, rx, ry = lens
        wx, wy, ww, wh = p.window_mm
        if x-rx < wx or y-ry < wy or x+rx > wx+ww or y+ry > wy+wh:
            raise ValueError("The encoded lens must fit in the fixed sleeve window")
        return cls(source, lens)

    def proof_box(self, p, pull=0):
        x, y, rx, ry = self.lens
        return tuple(round(v/p.pixel_mm) for v in (x+pull-rx-2, y-ry-2, x+pull+rx+2, y+ry+2))

    def register(self, image, p):
        """Place the photographed glass at the insert's actual lens ellipse."""
        cx, cy, rx, ry = self.lens
        sx, sy, sw, sh = self.source_lens
        ax, ay = sw/rx, sh/ry
        matrix = (ax, 0, (sx-cx*ax)/p.pixel_mm, 0, ay, (sy-cy*ay)/p.pixel_mm)
        return image.transform(p.canvas_px, Image.Transform.AFFINE, matrix,
                               resample=Image.Resampling.BICUBIC, fillcolor=image.getpixel((0, 0)))


SHUTTER_LABELS = ("闭合", "微开", "半开", "露花")


def shutter_frames(p, design, photo, grain):
    """Illustrate the closed, small and half pupils on copies of one open photograph."""
    if p.frame_count != len(SHUTTER_LABELS) or p.sleeve is None:
        raise ValueError("The four shutter frames need a matching four-phase sleeve")
    flower = design.register(photo, p)
    px = p.pixel_mm
    cx, cy, rx, ry = design.lens
    box = design.proof_box(p)
    background = flower.crop(box)
    width, height = background.size
    y, x = np.ogrid[:height, :width]
    rho = np.hypot(((x+box[0]+.5)*px-cx)/rx, ((y+box[1]+.5)*px-cy)/ry)
    glass = Image.fromarray((np.clip((1-rho)*min(rx, ry)/px, 0, 1)*255).astype("uint8"))
    texture = camera.blade_texture(grain)
    tx, ty, tw, th = camera.TEX_BOX

    def leaf_at(index, angle):
        # Invert the printed pose: crop pixel -> lens -> leaf -> texture.
        azimuth = -index*math.tau/camera.COUNT
        def source_at(x, y):
            point = (((x+box[0])*px-cx)*camera.LENS/rx, ((y+box[1])*px-cy)*camera.LENS/ry)
            lx, ly = camera.about_pivot(camera.rotate(point, azimuth), -angle)
            return ((lx-tx)*texture.width/tw, (ly-ty)*texture.height/th)

        u, v = source_at(0, 0)
        ux, vx = source_at(1, 0)
        uy, vy = source_at(0, 1)
        return texture.transform(background.size, Image.Transform.AFFINE,
                                 (ux-u, uy-u, u, vx-v, vy-v, v), Image.Resampling.BICUBIC)

    frames = []
    # These static poses expose approximately 0%, 10% and 50% of the lens area.
    for degrees in (-7, 9, 31):
        angle = math.radians(degrees)
        first = leaf_at(0, angle)
        patch = background.convert("RGBA")
        patch.alpha_composite(first)
        for i in range(1, camera.COUNT):
            leaf = leaf_at(i, angle)
            patch.alpha_composite(leaf)
        # Complete the cyclic overlap where the first blade crosses the last.
        seam = first.copy()
        seam.putalpha(ImageChops.multiply(first.getchannel("A"), leaf.getchannel("A")))
        patch.alpha_composite(seam)
        frame = flower.copy()
        frame.paste(patch.convert("RGB"), box, glass)
        frames.append(frame)
    return [*frames, flower]
