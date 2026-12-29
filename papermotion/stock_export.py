"""Publish interchangeable prints for the same, already cut sleeve."""
import base64
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

import numpy as np
from PIL import Image, ImageColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .camera_export import _photo
from .core import normalize_frames, normalize_insert
from .export import FONT_BOLD, _crop_marks, _raster_at, _register_fonts, _ruler
from .radial import RadialReveal
from .sleeve import ExistingSleeve, existing_face, path_data
from .sleeve_export import _print_font, _text
from .stock_art import make_specimens


WEB = Path(__file__).with_name("web")
PAPER_BACK = "#fffaf0"
TABLE = "#ece8df"
METHODS = {"pair": "两幅交织", "moire": "莫尔纹", "edge": "套口逐段显露", "panorama": "全程连续揭画",
           "feed": "光栅移像", "rotation": "光栅旋转"}


def proof_region(card, p, distance, box, width=480):
    """Sample the moving, trimmed print through the actual slots in sleeve coordinates."""
    x0, y0, w, h = box
    scale = w / width
    height = round(h / scale)
    x = x0 + (np.arange(width)[None, :] + .5) * scale
    y = y0 + (np.arange(height)[:, None] + .5) * scale
    face = existing_face(p)
    inset = (face.height - p.insert_height_mm) / 2
    sleeve = (x >= 0) & (x < face.width) & (y >= 0) & (y < face.height)
    paper = ((x >= distance) & (x < distance + p.insert_width_mm) &
             (y >= inset) & (y < inset + p.insert_height_mm))
    wx, wy, ww, wh = p.window_mm
    clear = ((x >= wx) & (x < wx + ww) & (y >= inset + wy) & (y < inset + wy + wh) &
             ((x - p.grid_origin_mm) % p.period_mm < p.slit_width_mm))
    sample = card.ink.transform((width, height), Image.Transform.AFFINE,
        (scale / p.pixel_mm, 0, (x0 - distance) / p.pixel_mm,
         0, scale / p.pixel_mm, (y0 - inset) / p.pixel_mm),
        resample=Image.Resampling.BILINEAR, fillcolor=PAPER_BACK)
    pixels = np.array(sample)
    pixels[~paper] = ImageColor.getrgb(TABLE)
    pixels[sleeve & ~paper] = ImageColor.getrgb(PAPER_BACK)
    pixels[sleeve & ~clear] = ImageColor.getrgb(p.sleeve.color)
    return Image.fromarray(pixels)


def _proofs(card, p):
    if card.mode == "panorama":
        length = p.sleeve.width_mm
        # Each proof contains the actual mouth and the entire exposed length of paper.
        return [(pull, label, proof_region(card, p, pull, (-3, -2, length+p.insert_width_mm+6,
                                                            p.sleeve.height_mm+4), width=700))
                for pull, label in [(0,"插到底"),(length/2,"抽出一半"),(length,"整张抽出")]]
    if card.mode == "edge":
        return [(end, panel.label, proof_region(card, p, end,
                 (p.sleeve.width_mm - 3, 0, 40, 29)))
                for panel in card.panels for _, end in [panel.pull_range(p.sleeve.width_mm)]]
    cx, cy, rx, ry = card.focus
    cy += (p.sleeve.height_mm - p.insert_height_mm) / 2
    if card.mode in ("feed", "rotation"):
        if card.mode == "rotation":
            cx, cy, rx, ry = 37, 61 + (p.sleeve.height_mm-p.insert_height_mm)/2, 23, 23
        else:
            cx, rx = 80, 35
        labels = (("张嘴", "蓝珠左移", "合嘴") if card.mode == "feed" else
                  ("起点", "顺时针转动", "继续转动"))
        return [(d, label, proof_region(card, p, d, (cx-rx, cy-ry, 2*rx, 2*ry)))
                for d, label in zip((0, card.cycle/4, card.cycle/2), labels)]
    labels = (*card.labels, card.labels[0]) if card.mode == "pair" else ("起点", "明纹移过", "一段纹距")
    return [(d, label, proof_region(card, p, d, (cx-rx, cy-ry, 2*rx, 2*ry)))
            for d, label in zip((0, card.cycle/2, card.cycle), labels)]


def _page(c, card, p, index, total, proofs):
    ink, gray, accent = "#272921", "#56594c", "#98462c"
    _text(c, 15.5, 15, "PAPER MOTION KIT", 9, accent, FONT_BOLD)
    _text(c, 175, 15, f"{index:02d}   /   {total:02d}", 9, ink, FONT_BOLD)
    _text(c, 15.5, 30, card.title, 24, ink)
    _text(c, 15.5, 39, f"{METHODS[card.mode]}    /    竖栅封套用单面内卡", 10, gray)
    w, h = p.insert_width_mm, p.insert_height_mm
    x, top = (210-w)/2, 52
    _raster_at(c, card.ink, p, x, 297-top-h)
    _crop_marks(c, x, 297-top-h, w, h)
    _text(c, x, 160, f"沿四角裁标裁成 {w:g} × {h:g} mm。图案朝向竖栅，从右侧插到底。", 9, ink)

    _text(c, x, 180, "抽拉校样", 14, ink)
    _text(c, x, 188, card.note, 9, gray)
    for i, (distance, label, image) in enumerate(proofs):
        left = x + i*61
        factor = min(55/image.width, 34/image.height)
        pw, ph = image.width*factor, image.height*factor
        _photo(c, image, left, 194, pw, ph)
        _text(c, left, 194+ph+6, f"{distance:g} mm   {label}" if card.mode=="panorama"
              else f"{distance:.2f} mm   {label}", 9, ink)
    _text(c, x, 254, "A4 单面，选择实际大小或 100%。量下面的标尺，印准后再裁卡。", 9, ink)
    _text(c, x, 263, f"封套按商品图估算，栅距 {p.period_mm:.2f} mm，透光缝 {p.slit_width_mm:.2f} mm。", 9, gray)
    _ruler(c, x, 19, 50)
    _ruler(c, 190, 58, 50, vertical=True)
    c.showPage()


def _write_prints(outdir, cards, p):
    _register_fonts()
    _print_font()
    paths = {"print_pdf": outdir / "print-kit.pdf", "png_pack": outdir / "print-pack.zip"}
    book = canvas.Canvas(str(paths["print_pdf"]), pagesize=A4, invariant=True)
    book.setTitle(f"竖栅抽拉卡 · {len(cards)} 款内卡")
    with ZipFile(paths["png_pack"], "w") as archive:
        for i, card in enumerate(cards, 1):
            png = outdir / f"stock-{card.key}.png"
            card.ink.save(png, dpi=(p.effective_dpi, p.effective_dpi))
            archive.writestr(ZipInfo(png.name), png.read_bytes())
            single_path = png.with_suffix(".pdf")
            sheet = canvas.Canvas(str(single_path), pagesize=A4, invariant=True)
            sheet.setTitle("竖栅抽拉卡 · " + card.title)
            proofs = _proofs(card, p)
            for document in (book, sheet):
                _page(document, card, p, i, len(cards), proofs)
            sheet.save()
            paths[card.key + "_png"] = png
            paths[card.key + "_pdf"] = single_path
    book.save()
    return paths


def _model(cards, p, layout):
    face = existing_face(p)
    return {
        "width": face.width, "height": face.height, "trim": [p.insert_width_mm, p.insert_height_mm],
        "inset": (face.height-p.insert_height_mm)/2, "period": p.period_mm, "slit": p.slit_width_mm,
        "window": p.window_mm, "slotCount": len(face.holes),
        "lastSlotEdge": face.holes[-1][0] + face.holes[-1][2],
        "travelMm": face.width, "paperAtMouthMm": face.width-p.insert_width_mm,
        "layout": layout,
        "items": [{
            "key": card.key, "title": card.title, "mode": card.mode, "method": METHODS[card.mode],
            "focus": card.focus, "cycle": card.cycle, "labels": card.labels, "note": card.note,
            "stages": [panel.pull_range(face.width) for panel in card.panels],
        } for card in cards],
    }


def _fragment(model, cards, p, compact):
    face = existing_face(p)
    shape = path_data(face.outline) + " " + " ".join(
        f"M{x:.6f} {y:g}h{w:.6f}v{h:g}h{-w:.6f}Z" for x, y, w, h in face.holes)
    published = []
    for item, card in zip(model["items"], cards):
        pitch = p.pixel_mm
        source = f"stock-{card.key}.png"
        image = card.ink
        if compact:
            # Eight lossless samples per 24-pixel print strip, anchored at zero.
            image = image.reduce(3)
            pitch *= 3
            data = BytesIO()
            image.save(data, "WEBP", lossless=True, exact=True, method=4)
            source = "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode()
        published.append({**item, "src": source,
                          "imageMm": [image.width*pitch, image.height*pitch]})
    options = "".join(f'<option value="{item["key"]}">{escape(item["title"])}</option>'
                      for item in published)
    scan = model["layout"] == "scanimation"
    long_draw = model["layout"] != "sampler"
    values = {
        "OPTIONS": options, "WIDTH": face.width, "HEIGHT": face.height, "W": p.insert_width_mm,
        "H": p.insert_height_mm, "INSET": model["inset"], "FACE": shape, "RED": p.sleeve.color,
        "BACK": PAPER_BACK, "MODEL": json.dumps({**model, "items": published},
                      ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
        "CONTROLLER": (WEB/"stock.js").read_text(encoding="utf-8"),
        "DETAIL": "栅窗放大" if scan else "套口近看" if long_draw else "近看",
        "NUDGE": (('<div class="sc-nudge" role="group" aria-label="微调拉距">'
                   '<button class="btn" data-nudge="-1" type="button" aria-label="向左微移">←</button>'
                   f'<span class="text-small">微移 {p.period_mm/4:g} mm</span>'
                   '<button class="btn" data-nudge="1" type="button" aria-label="向右微移">→</button>'
                   '</div>') if scan else ""),
        "FULLPRESSED": "true" if long_draw else "false", "DETAILPRESSED": "false" if long_draw else "true",
        "INITIALMAX": face.width if long_draw else p.period_mm,
        "INITIALBOX": f"-5 -6 {face.width+p.insert_width_mm+10:g} {face.height+12:g}" if long_draw else "53 30 97 58",
        "FIRSTTITLE": escape(cards[0].title),
    }
    return re.sub(r"__([A-Z]+)__", lambda match: str(values[match[1]]),
                  (WEB/"stock-fragment.html").read_text(encoding="utf-8"))


def export_collection(outdir, p, camera_config, layout="sampler"):
    config = json.loads(camera_config.read_text(encoding="utf-8"))
    animation = config["animation"]
    if layout == "full-draw":
        from .panorama import make_panoramas
        if not isinstance(p.sleeve, ExistingSleeve):
            raise ValueError("Full-draw inserts use the existing slotted sleeve")
        sources = {"open_photo": camera_config.parent / animation["files"][1]}
        cards = make_panoramas(p, normalize_insert(sources["open_photo"], p), animation["source_lens_mm"])
    elif layout in ("sampler", "scanimation"):
        sources = {f"frame_{i}": camera_config.parent / name for i, name in enumerate(animation["files"])}
        frames = normalize_frames(sources.values(), p, config.get("placement_mm"))
        registration = RadialReveal.from_spec(p, animation)
        if layout == "scanimation":
            from .scan_art import make_scanimations
            cards = make_scanimations(p, frames, registration)
        else:
            cards = make_specimens(p, frames, registration)
    else:
        raise ValueError("Unknown stock collection layout: " + str(layout))
    paths = _write_prints(outdir, cards, p)
    model = _model(cards, p, layout)
    compact = _fragment(model, cards, p, compact=True)
    if len(compact.encode()) >= 1_000_000:
        raise ValueError("The embedded print sampler exceeds the 1 MB limit")
    paths["printed_layers"] = outdir/"stock-card-layers.html"
    paths["printed_layers"].write_text(compact, encoding="utf-8")
    page = (WEB/"stock-page.html").read_text(encoding="utf-8")
    title = "整张抽出的竖栅卡" if layout=="full-draw" else "竖栅抽拉卡印样室"
    intro = (f"握住红色封套，向右抽出整张纸。从插到底到完全取出共 {p.sleeve.width_mm:g} mm。"
             if layout=="full-draw" else "选一张内卡，慢慢向右拖。红色封套固定在桌面上。")
    reference = ""
    if layout == "scanimation":
        title = "栅窗里的纸上动画"
        intro = "向右慢慢拖，看红色竖缝里的图案。抽完整张纸，就能看到组成动作的印纹。"
        reference = ('<p class="instructions"><a href="https://michaelbach.de/ot/mot-scanimation/">'
                     'Michael Bach 的光栅动画示例 ↗</a></p>')
    for token, value in {"__TITLE__": title, "__INTRO__": intro, "__FIRSTTITLE__": cards[0].title,
                         "__METHOD__": METHODS[cards[0].mode], "__FIRSTKEY__": cards[0].key,
                         "__COUNT__": str(len(cards))}.items():
        page = page.replace(token, escape(value))
    page = page.replace("__REFERENCE__", reference)
    page = page.replace("__SAMPLER__", _fragment(model, cards, p, compact=False))
    for key, name in [("preview", "preview.html"), ("print_preview", "print-proof.html")]:
        paths[key] = outdir/name
        paths[key].write_text(page, encoding="utf-8")
    return paths, model, {"camera_project": camera_config, **sources}
