"""Print a centre-first reveal for one outward stroke behind a 50% duty grille."""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from PIL import Image, ImageDraw

from . import camera
from .core import Profile
from .sleeve import ExistingSleeve
from .shutter import CameraRegistration


@dataclass(frozen=True)
class RadialReveal(CameraRegistration):
    stroke: float

    @classmethod
    def from_spec(cls, p: Profile, spec):
        if not isinstance(p.sleeve, ExistingSleeve) or p.frame_count != 2:
            raise ValueError("The radial reveal requires a fixed sleeve with equal slits and ribs")
        camera_art = CameraRegistration.from_spec(p, spec)
        stroke = spec.get("stroke_mm")
        if (type(stroke) not in (int, float) or not math.isfinite(stroke) or
                not 0 < stroke <= min(p.slit_width_mm, p.max_pull_mm) or
                p.slit_width_mm-stroke > p.pixel_mm/2):
            raise ValueError("stroke_mm must traverse one slit to within half a print sample")
        return cls(camera_art.source_lens, camera_art.lens, stroke)


def _opening_times(radius_px):
    """First exposure of each point as eight illustrated blade edges recede."""
    size = 2*radius_px+1
    first = np.ones((size, size), np.float32)
    outline, _ = camera.blade_outline()
    scale = radius_px/camera.LENS
    for step in range(48, -1, -1):
        t = step/48
        leaf = [camera.about_pivot(pt, camera.BLADE_ANGLE*t) for pt in outline]
        mask = Image.new("1", (size, size))
        draw = ImageDraw.Draw(mask)
        for i in range(camera.COUNT):
            points = (camera.rotate(pt, i*math.tau/camera.COUNT) for pt in leaf)
            draw.polygon([(radius_px+x*scale, radius_px+y*scale) for x, y in points], fill=1)
        first[~np.asarray(mask)] = t
    return first


def encode_radial(frames, p: Profile, design: RadialReveal):
    """Encode the reveal in the ink. Viewing it requires only translating this bitmap."""
    px, slit = p.pixel_mm, p.slit_width_mm
    cx, cy, rx, ry = design.lens
    closed, flower = [np.asarray(design.register(im, p)) for im in frames]
    width, height = p.canvas_px
    clear = p.strip_indices() % 2 == 0
    ink = closed.copy()
    paper_x = (np.arange(width)+.5)*px
    ys = np.flatnonzero(np.abs((np.arange(height)+.5)*px-cy) <= ry)
    xs = np.flatnonzero(np.abs(paper_x-cx) <= rx)
    x = paper_x[xs]
    y = (ys[:,None]+.5)*px
    # Paired halves enter the left edge and leave the right edge at the same pull.
    # Keep photographic detail in paper coordinates so the barrel stays intact.
    pair_x = x+np.where(clear[xs], 0, slit)
    left = p.grid_origin_mm + np.floor((pair_x-p.grid_origin_mm)/p.period_mm)*p.period_mm
    crossing = (left+slit-pair_x)/design.stroke
    # Use the same timing on a complete slit at a given height. Otherwise one
    # band's left and right edges would encode two different aperture boundaries.
    radius = max(p.strip_px, round(max(rx, ry)/px))
    mid_stroke_x = left+slit/2-design.stroke/2
    ix = np.clip(np.rint(radius*(1+(mid_stroke_x-cx)/rx)).astype(int), 0, 2*radius)
    iy = np.clip(np.rint(radius*(1+(y-cy)/ry)).astype(int), 0, 2*radius)
    opening = _opening_times(radius)[iy, ix]
    # Use part of the stroke to build up the light at the outer edge too.
    # A soft band spans several print samples even on a 300 dpi desk printer.
    gate = np.clip((crossing-(.04+.74*opening))/.24+.5, 0, 1)
    gate = gate*gate*(3-2*gate)
    strength = np.where(clear[xs], 1-.28*gate, .10+.90*gate)
    edge = np.clip((1-np.hypot((x-cx)/rx,(y-cy)/ry))/.055, 0, 1)
    region = np.ix_(ys, xs)
    colour = np.where(clear[xs][None,:,None], closed[region], flower[region])
    charcoal = np.array([38, 36, 34])
    screened = charcoal + (colour-charcoal)*strength[...,None]
    ink[region] = np.rint(closed[region] + edge[...,None]*(screened-closed[region])).astype(np.uint8)
    image = Image.fromarray(ink)
    # At the end of the short stroke the registration tick first meets the mouth.
    tick = p.sleeve.width_mm-design.stroke
    if 0 < tick < p.insert_width_mm:
        top = min(6, p.window_mm[1]/3)
        ImageDraw.Draw(image).line([(round(tick/px), round(top/px)),
                                    (round(tick/px), round(2*top/px))],
                                   fill="#393932", width=max(1, round(.22/px)))
    return image
