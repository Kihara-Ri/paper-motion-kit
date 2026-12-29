"""Physical-size PDF/SVG export for a fixed-barrier, moving-insert prototype.

All scene coordinates are millimetres measured from the insert's top-left.
The PDF preserves the profile's physical pitch; it never uses fit-to-page.
The SVGs are print/cut references, not validated sleeve manufacturing files.
"""

from __future__ import annotations

from io import BytesIO
import math
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from PIL import Image, ImageChops, ImageDraw
import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


PAGE_W, PAGE_H = A4
CARD_TOP_MM = 244.0
MAX_WIDTH_MM = 174.0
MAX_HEIGHT_MM = 172.0
MARGIN_MM = 18.0
FONT_REGULAR = "PMK-Vera"
FONT_BOLD = "PMK-Vera-Bold"


def _register_fonts() -> None:
    """Load and embed the unmodified TrueType fonts shipped with ReportLab.

    Source: reportlab/fonts/Vera.ttf and VeraBd.ttf. Bitstream Vera fonts
    copyright (c) 2003 Bitstream, Inc.; Bitstream Vera is its trademark.
    The complete permission notice accompanies the dependency at
    reportlab/fonts/bitstream-vera-license.txt. No font files are vendored here.
    """
    font_dir = Path(reportlab.__file__).resolve().parent / "fonts"
    registered = set(pdfmetrics.getRegisteredFontNames())
    for name, filename in ((FONT_REGULAR, "Vera.ttf"), (FONT_BOLD, "VeraBd.ttf")):
        path = font_dir / filename
        if not path.is_file():
            raise FileNotFoundError(
                f"Required embedded PDF font not found: {path}. "
                "Install a complete ReportLab distribution; no substitute font is used."
            )
        if name not in registered:
            pdfmetrics.registerFont(TTFont(name, str(path)))


def _num(value: float) -> str:
    """Compact decimal millimetres, with enough precision for fine stripes."""
    return f"{float(value):.9f}".rstrip("0").rstrip(".") or "0"


def _rgb(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    paper = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    return Image.alpha_composite(paper, rgba).convert("RGB")


def _image_reader(image: Image.Image) -> ImageReader:
    buf = BytesIO()
    _rgb(image).save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)


def _validate(profile: Any, image: Image.Image, front: Image.Image | None) -> None:
    width = float(profile.insert_width_mm)
    height = float(profile.insert_height_mm)
    pixel_mm = float(profile.pixel_mm)
    slit = float(profile.slit_width_mm)
    if not all(math.isfinite(n) and n > 0 for n in (width, height, pixel_mm, slit)):
        raise ValueError("Insert size, pixel size, and slit width must be finite and positive.")
    if getattr(profile, "sleeve", None) is None and (width > MAX_WIDTH_MM or height > MAX_HEIGHT_MM):
        raise ValueError(
            f"A4 export allows at most {MAX_WIDTH_MM:g} x {MAX_HEIGHT_MM:g} mm "
            "with instructions and outside crop marks. No automatic scaling is performed."
        )
    expected = tuple(profile.canvas_px)
    if image.size != expected:
        raise ValueError(f"Interlaced canvas is {image.size}; expected {expected}.")
    if front is not None and front.size != expected:
        raise ValueError(f"Front canvas is {front.size}; expected {expected}.")
    if front is not None:
        expected_alpha = Image.new("L", expected, 255)
        x0, y0, x1, y1 = profile.window_box_px
        ImageDraw.Draw(expected_alpha).rectangle((x0, y0, x1 - 1, y1 - 1), fill=0)
        if ImageChops.difference(front.convert("RGBA").getchannel("A"), expected_alpha).getbbox():
            raise ValueError("Front alpha must match the profile's rectangular aperture. Use prepare_front() first.")
    x, y, w, h = map(float, profile.window_mm)
    if not all(math.isfinite(n) for n in (x, y, w, h)):
        raise ValueError("Window coordinates must be finite.")
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width + 1e-8 or y + h > height + 1e-8:
        raise ValueError("Window must be fully inside the insert artboard.")
    if int(profile.frame_count) < 2:
        raise ValueError("At least two frames are required.")
    # Ceil-rounded canvases may extend by one pixel. Never shrink them to trim.
    natural_w, natural_h = image.width * pixel_mm, image.height * pixel_mm
    if natural_w < width - 1e-8 or natural_h < height - 1e-8:
        raise ValueError("Raster canvas does not cover the physical insert.")


def _paragraph(c: canvas.Canvas, text: str, x_mm: float, top_mm: float,
               width_mm: float = 174, size: float = 8.6, leading: float = 12) -> float:
    c.setFont(FONT_REGULAR, size)
    y = top_mm * mm
    for line in simpleSplit(text, FONT_REGULAR, size, width_mm * mm):
        c.drawString(x_mm * mm, y, line)
        y -= leading
    return y / mm


def _header(c: canvas.Canvas, title: str, subtitle: str, profile: Any) -> None:
    c.setFillColor(colors.HexColor("#182530"))
    c.setFont(FONT_BOLD, 16)
    c.drawString(MARGIN_MM * mm, 279 * mm, title)
    _paragraph(c, subtitle, MARGIN_MM, 270, size=9.2)
    c.setStrokeColor(colors.HexColor("#bcc5cb"))
    c.setLineWidth(0.5)
    c.line(18 * mm, 263 * mm, 192 * mm, 263 * mm)
    c.setFont(FONT_REGULAR, 8)
    name = str(profile.name)
    display_name = name if name.isascii() else "custom-profile (name in project metadata)"
    if len(display_name) > 65:
        display_name = display_name[:62] + "..."
    c.drawString(18 * mm, 256 * mm, f"Profile: {display_name}")
    c.drawRightString(192 * mm, 256 * mm,
                     f"{profile.insert_width_mm:g} x {profile.insert_height_mm:g} mm")


def _footer(c: canvas.Canvas, page: int) -> None:
    c.setFillColor(colors.HexColor("#455361"))
    c.setFont(FONT_REGULAR, 8)
    c.drawString(18 * mm, 15 * mm, "PAPER MOTION KIT  /  Prototype - not physically print-tested")
    c.drawRightString(192 * mm, 15 * mm, f"{page} / 4")


def _placement(profile: Any) -> tuple[float, float, float, float]:
    width = float(profile.insert_width_mm)
    height = float(profile.insert_height_mm)
    return (210.0 - width) / 2.0, CARD_TOP_MM - height, width, height


def _crop_marks(c: canvas.Canvas, x: float, y: float, w: float, h: float) -> None:
    """Marks outside trim; no border printed over the moving artwork."""
    gap, length = 1.2, 3.0
    c.saveState()
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.35)
    for cx, sx in ((x, -1), (x + w, 1)):
        for cy, sy in ((y, -1), (y + h, 1)):
            c.line((cx + sx * gap) * mm, cy * mm,
                   (cx + sx * (gap + length)) * mm, cy * mm)
            c.line(cx * mm, (cy + sy * gap) * mm,
                   cx * mm, (cy + sy * (gap + length)) * mm)
    c.restoreState()


def _ruler(c: canvas.Canvas, x_mm: float, y_mm: float, length_mm: float = 50.0,
           vertical: bool = False) -> None:
    c.saveState()
    c.setStrokeColor(colors.black)
    c.setFillColor(colors.black)
    c.setLineWidth(0.5)
    if vertical:
        c.line(x_mm * mm, y_mm * mm, x_mm * mm, (y_mm - length_mm) * mm)
    else:
        c.line(x_mm * mm, y_mm * mm, (x_mm + length_mm) * mm, y_mm * mm)
    for t in range(int(length_mm) + 1):
        mark = 2.3 if t % 10 == 0 else (1.7 if t % 5 == 0 else 0.8)
        if vertical:
            c.line((x_mm - mark) * mm, (y_mm - t) * mm, x_mm * mm, (y_mm - t) * mm)
        else:
            c.line((x_mm + t) * mm, y_mm * mm, (x_mm + t) * mm, (y_mm + mark) * mm)
    c.setFont(FONT_REGULAR, 8)
    if vertical:
        c.saveState()
        c.translate((x_mm + 4) * mm, (y_mm - length_mm / 2) * mm)
        c.rotate(90)
        c.drawCentredString(0, 0, f"{length_mm:.2f} mm")
        c.restoreState()
    else:
        c.drawCentredString((x_mm + length_mm / 2) * mm, (y_mm - 5) * mm,
                           f"{length_mm:.2f} mm")
    c.restoreState()


def _raster_at(c: canvas.Canvas, image: Image.Image, profile: Any, x: float, y: float) -> None:
    """Place the trim's lower-left at (x, y) mm, anchoring samples at top-left."""
    w, h = profile.insert_width_mm, profile.insert_height_mm
    natural_w = image.width * float(profile.pixel_mm)
    natural_h = image.height * float(profile.pixel_mm)
    c.saveState()
    clip = c.beginPath()
    clip.rect(x * mm, y * mm, w * mm, h * mm)
    c.clipPath(clip, stroke=0, fill=0)
    c.drawImage(_image_reader(image), x * mm, (y + h - natural_h) * mm,
                width=natural_w * mm, height=natural_h * mm,
                preserveAspectRatio=False, mask=None)
    c.restoreState()


def _draw_raster(c: canvas.Canvas, image: Image.Image, profile: Any) -> None:
    x, y, _, _ = _placement(profile)
    _raster_at(c, image, profile, x, y)


def _window_placement(profile: Any) -> tuple[float, float, float, float]:
    x, y, w, h = _placement(profile)
    wx, wy, ww, wh = map(float, profile.window_mm)
    return x + wx, y + h - wy - wh, ww, wh


def _draw_barrier(c: canvas.Canvas, profile: Any) -> None:
    x, y, w, h = _placement(profile)
    wx, wy, ww, wh = _window_placement(profile)
    slit = float(profile.slit_width_mm)
    period = slit * int(profile.frame_count)
    c.setFillColor(colors.black)
    c.rect(x * mm, y * mm, w * mm, h * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.rect(wx * mm, wy * mm, ww * mm, wh * mm, stroke=0, fill=1)
    c.saveState()
    clip = c.beginPath()
    clip.rect(wx * mm, wy * mm, ww * mm, wh * mm)
    c.clipPath(clip, stroke=0, fill=0)
    c.setFillColor(colors.black)
    # Phase is locked to insert x=0, not to the window's left edge.
    for n in range(math.ceil(w / period) + 1):
        c.rect((x + n * period + slit) * mm, wy * mm,
               (period - slit) * mm, wh * mm, stroke=0, fill=1)
    c.restoreState()


def _page_notes(c: canvas.Canvas, profile: Any, lines: list[str]) -> None:
    _, y, _, _ = _placement(profile)
    c.setFillColor(colors.HexColor("#263642"))
    top = y - 9.0
    for text in lines:
        top = _paragraph(c, text, 18, top, size=8.5, leading=11) - 3.1


def _svg_header(profile: Any, title: str, description: str) -> str:
    width, height = _num(profile.insert_width_mm), _num(profile.insert_height_mm)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" '
        f'viewBox="0 0 {width} {height}">\n'
        f'  <title>{escape(title)}</title>\n'
        f'  <desc>{escape(description)}</desc>\n'
    )


def _write_svgs(outdir: Path, profile: Any) -> dict[str, Path]:
    w, h = float(profile.insert_width_mm), float(profile.insert_height_mm)
    wx, wy, ww, wh = map(float, profile.window_mm)
    outer_path = f"M0 0 H{_num(w)} V{_num(h)} H0 Z"
    window_path = f"M{_num(wx)} {_num(wy)} h{_num(ww)} v{_num(wh)} h-{_num(ww)} Z"
    common = "Millimetres. Origin is insert top-left. Do not fit or rescale on import. "

    trim_path = outdir / "insert-trim.svg"
    trim_path.write_text(
        _svg_header(profile, "Moving insert trim contour", common +
                    "A single rectangular trim reference. Keep all profile-defined blank margins.") +
        f'  <path id="insert-trim" d="{outer_path}" fill="none" stroke="#c8006e" '
        'stroke-width="0.1"/>\n</svg>\n', encoding="utf-8"
    )

    front_path = outdir / "front-cut.svg"
    front_path.write_text(
        _svg_header(profile, "Front panel cut references", common +
                    "Outer trim and rectangular viewing aperture only. This is not a complete sleeve dieline: "
                    "guides, glue tabs, tolerances, stops, and material strength are not specified or validated.") +
        '  <g id="cut-reference" fill="none" stroke="#c8006e" stroke-width="0.1">\n' +
        f'    <path id="front-outline" d="{outer_path}"/>\n' +
        f'    <path id="viewing-aperture" d="{window_path}"/>\n' +
        '  </g>\n</svg>\n', encoding="utf-8"
    )

    slit = float(profile.slit_width_mm)
    period = slit * int(profile.frame_count)
    barrier = [_svg_header(profile, "Fixed barrier print reference", common +
                           "Black is opaque; white slits must be transparent. Black shapes are print artwork, "
                           "not production laser-cut paths. Paper-slot fabrication needs separate bridge and "
                           "material-strength validation. Stripe phase is tied to insert x=0.")]
    barrier.append(
        f'  <defs><clipPath id="window"><rect x="{_num(wx)}" y="{_num(wy)}" '
        f'width="{_num(ww)}" height="{_num(wh)}"/></clipPath></defs>\n'
        '  <g id="print-artwork-not-cut-paths">\n'
        f'    <rect width="{_num(w)}" height="{_num(h)}" fill="#000"/>\n'
        f'    <rect x="{_num(wx)}" y="{_num(wy)}" width="{_num(ww)}" '
        f'height="{_num(wh)}" fill="#fff"/>\n'
        '    <g fill="#000" clip-path="url(#window)">\n'
    )
    for n in range(math.ceil(w / period) + 1):
        barrier.append(
            f'      <rect x="{_num(n * period + slit)}" y="{_num(wy)}" '
            f'width="{_num(period - slit)}" height="{_num(wh)}"/>\n'
        )
    barrier.append(
        '    </g>\n  </g>\n'
        f'  <path id="trim-reference" d="{outer_path}" fill="none" stroke="#c8006e" '
        'stroke-width="0.1"/>\n</svg>\n'
    )
    barrier_path = outdir / "barrier.svg"
    barrier_path.write_text("".join(barrier), encoding="utf-8")
    return {"insert_trim_svg": trim_path, "barrier_svg": barrier_path, "front_cut_svg": front_path}


def export_print_kit(outdir: str | Path, profile: Any, interlaced: Image.Image,
                     front: Image.Image | None = None, *, back: Image.Image | None = None,
                     panels=(), radial=None, shutter=None) -> dict[str, Path]:
    """Export the physical parts for the selected profile at their natural size."""
    _validate(profile, interlaced, front)
    _register_fonts()
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if getattr(profile, "sleeve", None) is not None:
        from .sleeve import ExistingSleeve
        from .sleeve_export import export_insert_kit, export_sleeve_kit
        if isinstance(profile.sleeve, ExistingSleeve):
            return export_insert_kit(outdir, profile, interlaced, back, panels=panels, radial=radial)
        return export_sleeve_kit(outdir, profile, interlaced, front, back, shutter=shutter)
    if back is not None:
        raise ValueError("Insert reverse printing requires a sleeve profile")
    pdf_path = outdir / "print-kit.pdf"
    temporary_pdf = outdir / ".print-kit.pdf.tmp"
    c = canvas.Canvas(str(temporary_pdf), pagesize=A4, pageCompression=1, invariant=1,
                      initialFontName=FONT_REGULAR)
    c.setTitle(f"Paper Motion Kit - {profile.name}")
    c.setAuthor("Paper Motion Kit")
    c.setSubject("Experimental fixed-barrier moving-insert print references; physical proof required")
    placement = _placement(profile)

    _header(c, "01  Moving insert", "Print at 100% / Actual size. Disable fit, shrink, borderless enlargement, and booklet layout.", profile)
    _draw_raster(c, interlaced, profile)
    _crop_marks(c, *placement)
    _page_notes(c, profile, [
        "Cut using the outside corner marks. Do not trim blank content margins: they are part of the coordinate system.",
        f"Sampling: {float(profile.effective_dpi):.3f} dpi. The bitmap is placed at its natural physical scale; "
        "any ceil-rounded excess pixels are clipped to the insert, not resized.",
        f"Intended motion: insert moves right; barrier stays fixed. Maximum designed pull: {float(profile.max_pull_mm):g} mm.",
        "This profile is not a measured vendor specification. Check the 50 mm rulers on page 4 before assembling.",
    ])
    _footer(c, 1)
    c.showPage()

    _header(c, "02  Fixed barrier", "Black must be opaque. White slits must be transparent; ordinary white paper will not work as an overlay.", profile)
    _draw_barrier(c, profile)
    _crop_marks(c, *placement)
    _page_notes(c, profile, [
        f"Clear slit: {profile.slit_width_mm:g} mm. Opaque bar: "
        f"{float(profile.slit_width_mm) * (int(profile.frame_count) - 1):g} mm. "
        f"Period: {float(profile.slit_width_mm) * int(profile.frame_count):g} mm. Frames: {int(profile.frame_count)}.",
        "For a test, print on transparency rated for your printer. Keep stripes vertical and parallel to the encoded image.",
        "This is stripe print artwork, not a validated laser-cut sleeve. Paper-slot fabrication needs bridges, guides, "
        "material testing, and separate manufacturing tolerances.",
        "All pages share the same top-left origin. Do not independently crop, stretch, rotate, or rescale any layer.",
    ])
    _footer(c, 2)
    c.showPage()

    _header(c, "03  Fixed front panel", "Decorative front artwork and a rectangular viewing-aperture reference. The front panel does not move.", profile)
    if front is not None:
        _draw_raster(c, front, profile)
    else:
        x, y, w, h = placement
        c.setFillColor(colors.HexColor("#f5f5f5"))
        c.rect(x * mm, y * mm, w * mm, h * mm, stroke=0, fill=1)
    wx, wy, ww, wh = _window_placement(profile)
    c.saveState()
    c.setStrokeColor(colors.HexColor("#c8006e"))
    c.setLineWidth(0.55)
    c.setDash(2, 2)
    c.rect(wx * mm, wy * mm, ww * mm, wh * mm, fill=0, stroke=1)
    c.restoreState()
    _crop_marks(c, *placement)
    _page_notes(c, profile, [
        "The magenta rectangle marks the viewing aperture to remove from this front panel only. "
        "Do not cut the barrier grid into disconnected strips.",
        "The example uses a rectangular window. A circular or custom front aperture is a separate scene design; "
        "it must stay inside the barrier's active area.",
        "This page does not provide glue tabs, guide rails, paper-thickness clearance, or a travel stop. "
        "Use a compatible sleeve or design and test these mechanical parts separately.",
    ])
    _footer(c, 3)
    c.showPage()

    _header(c, "04  Scale and pitch checks", "Print this page first at 100% / Actual size. These checks do not certify a printer or a vendor mask.", profile)
    c.setFillColor(colors.black)
    _paragraph(c, "1. Measure both rulers with a physical ruler. Each must measure exactly 50 mm. "
               "Correct printer scaling before judging the stripe tests.", 18, 244, width_mm=139)
    _ruler(c, 27, 226)
    _ruler(c, 180, 233, vertical=True)
    _paragraph(c, "2. Candidate stripe pitches. Multipliers change stripe spacing only, not the page or insert size.",
               18, 207, width_mm=149)
    base_slit = float(profile.slit_width_mm)
    for row, scale in enumerate((0.98, 0.99, 1.00, 1.01, 1.02)):
        y = 183 - row * 20
        slit = base_slit * scale
        period = slit * int(profile.frame_count)
        c.setFillColor(colors.black)
        c.setFont(FONT_BOLD, 9)
        c.drawString(18 * mm, (y + 3) * mm, f"{scale:.2f}x")
        c.setFont(FONT_REGULAR, 7.5)
        c.drawString(18 * mm, (y - 1) * mm, f"P={period:.5f} mm")
        c.saveState()
        clip = c.beginPath()
        clip.rect(50 * mm, y * mm, 120 * mm, 10 * mm)
        c.clipPath(clip, stroke=0, fill=0)
        for n in range(math.ceil(120 / period) + 1):
            c.rect((50 + n * period + slit) * mm, y * mm,
                   (period - slit) * mm, 10 * mm, stroke=0, fill=1)
        c.restoreState()
    y = _paragraph(c, "3. Hold the existing physical barrier over one row with its stripes parallel, and shift it slightly. "
                   "Look for the most uniform response across the covered width. This is a coarse manual comparison, "
                   "not an automatic calibration result.", 18, 78, size=8.5) - 4
    y = _paragraph(c, "4. A better-looking candidate is not yet a production setting. Record the measured mask, printer, "
                   "paper, and scaling; update the profile and regenerate all affected files. Confirm with an actual "
                   "animation and check drift over the allowed pull distance.", 18, y, size=8.5) - 4
    _paragraph(c, "Do not combine a changed-pitch insert with the old nominal mask without checking the physical match. "
               "These pages are prototype references, not tested sleeve manufacturing drawings.", 18, y, size=8.5)
    _footer(c, 4)
    c.save()
    temporary_pdf.replace(pdf_path)
    paths = {"pdf": pdf_path}
    paths.update(_write_svgs(outdir, profile))
    return paths
