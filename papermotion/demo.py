"""Generated demonstration artwork; this is not a lens-mechanism simulation."""

from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageOps

from .core import Profile


def make_iris_frames(
    profile: Profile,
    blades: int = 9,
    subject: Image.Image | None = None,
) -> list[Image.Image]:
    """Make a cyclic illustrated aperture revealing one static subject.

    All frames retain identical coordinates. The paper's subsequent translation
    is deliberately not cancelled. The flower is small enough to leave travel
    allowance inside the profile's rectangular viewing window. An optional
    subject (e.g. an externally generated PNG) is contained and anchored ONCE,
    before making the frames. Its transparent areas reveal the dark lens
    background. No segmentation, per-frame cropping, or image deformation occurs.
    """
    if not isinstance(blades, int) or isinstance(blades, bool) or not 3 <= blades <= 16:
        raise ValueError("blades must be an integer from 3 through 16")
    x0, y0, x1, y1 = profile.window_box_px
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    radius = min(x1 - x0, y1 - y0) * 0.43
    travel = profile.max_pull_mm / profile.pixel_mm
    usable = max(2.0, min(radius * 0.53, radius - travel - 4))
    flower = Image.new("RGB", profile.canvas_px, (12, 12, 12))
    phases = [(1 - math.cos(2 * math.pi * i / profile.frame_count)) / 2
              for i in range(profile.frame_count)]
    if subject is None:
        flower_draw = ImageDraw.Draw(flower)
        petal_radius = usable * 0.30
        petal_offset = usable * 0.45
        for petal in range(5):
            angle = 2 * math.pi * petal / 5 - math.pi / 2
            px, py = cx + petal_offset * math.cos(angle), cy + petal_offset * math.sin(angle)
            flower_draw.ellipse((px - petal_radius, py - petal_radius, px + petal_radius, py + petal_radius), fill="white")
        center_r = usable * 0.15
        flower_draw.ellipse((cx - center_r, cy - center_r, cx + center_r, cy + center_r), fill=(75, 75, 75))
    else:
        if not isinstance(subject, Image.Image):
            raise ValueError("subject must be a PIL image")
        # An inscribed square fits any aspect ratio inside the largest opening.
        # Its radial clearance also covers the insert's full rightward travel.
        largest_hole = radius * (0.045 + 0.72 * max(phases))
        safe_radius = min(largest_hole * math.cos(math.pi / blades) - 2,
                          min(x1 - x0, y1 - y0) / 2 - travel - 2)
        side = int(math.floor(math.sqrt(2) * safe_radius * 0.9))
        if side < 2:
            raise ValueError("Window/travel leaves too little room for the subject")
        prepared = ImageOps.contain(subject.convert("RGBA"), (side, side), Image.Resampling.LANCZOS)
        anchor = (round(cx - prepared.width / 2), round(cy - prepared.height / 2))
        flower.paste(prepared, anchor, prepared.getchannel("A"))
    frames = []
    for openness in phases:
        hole_r = radius * (0.045 + 0.72 * openness)
        rotation = 0.18 * openness
        canvas = Image.new("RGB", profile.canvas_px, "white")
        draw = ImageDraw.Draw(canvas)
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=(68, 68, 68))
        for blade in range(blades):
            a = 2 * math.pi * blade / blades + rotation
            start = (cx + hole_r * math.cos(a), cy + hole_r * math.sin(a))
            control = (cx + radius * 0.67 * math.cos(a + 0.60), cy + radius * 0.67 * math.sin(a + 0.60))
            end = (cx + radius * math.cos(a + 0.48), cy + radius * math.sin(a + 0.48))
            points = []
            for sample in range(25):
                t = sample / 24
                points.append(((1 - t) ** 2 * start[0] + 2 * (1 - t) * t * control[0] + t * t * end[0],
                               (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * control[1] + t * t * end[1]))
            draw.line(points, fill=(225, 225, 225), width=max(2, round(radius * 0.018)))
        opening = [(cx + hole_r * math.cos(rotation + 2 * math.pi * i / blades),
                    cy + hole_r * math.sin(rotation + 2 * math.pi * i / blades)) for i in range(blades)]
        mask = Image.new("L", profile.canvas_px, 0)
        ImageDraw.Draw(mask).polygon(opening, fill=255)
        canvas.paste(flower, (0, 0), mask)
        draw = ImageDraw.Draw(canvas)
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline="black", width=max(2, round(radius * 0.018)))
        frames.append(canvas)
    return frames


def make_front(profile: Profile) -> Image.Image:
    """Simple geometric camera panel with a transparent RECTANGULAR window.

    The shape matches the v0 cut template. It is an assembly/sample panel, not an
    a camera reproduction. A user's illustrated front can replace it independently.
    """
    canvas = Image.new("RGBA", profile.canvas_px, "white")
    draw = ImageDraw.Draw(canvas)
    width, height = profile.canvas_px
    x0, y0, x1, y1 = profile.window_box_px
    unit = 1 / profile.pixel_mm
    stroke = max(2, round(0.35 * unit))
    margin = max(stroke * 2, round(4 * unit))
    top = max(margin, y0 - round(10 * unit))
    bottom = min(height - margin, y1 + round(8 * unit))
    left = max(margin, min(x0 - round(10 * unit), round(8 * unit)))
    right = min(width - margin, max(x1 + round(10 * unit), width - round(8 * unit)))
    if bottom > top and right > left:
        draw.rounded_rectangle((left, top, right, bottom), radius=round(3 * unit), fill=(230, 230, 230, 255), outline="black", width=stroke)
        body_line = min(y0, top + round(8 * unit))
        draw.line((left, body_line, right, body_line), fill="black", width=stroke)
        # Static top controls and grip stripe provide a camera-like silhouette.
        knob_w = max(4, round((right - left) * 0.13))
        knob_h = max(stroke, min(round(3 * unit), top - margin))
        if knob_h > 0:
            for knob_x in (left + round(5 * unit), right - knob_w - round(5 * unit)):
                draw.rectangle((knob_x, top - knob_h, knob_x + knob_w, top), fill=(180, 180, 180, 255), outline="black", width=stroke)
        grip_right = min(x0 - round(2 * unit), left + round(10 * unit))
        if grip_right > left + stroke:
            draw.rectangle((left + stroke, body_line + stroke, grip_right, bottom - stroke), fill=(85, 85, 85, 255))
    draw.rectangle((x0 - stroke, y0 - stroke, x1 + stroke - 1, y1 + stroke - 1), fill="black")
    draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(255, 255, 255, 0))
    return canvas
