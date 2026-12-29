"""Publish the hand-operated camera and its matching print stock."""
import base64
from html import escape
import json
from pathlib import Path
import re

from .camera import arc
from .camera_export import _cut_svg
from .lever import (LONG_ARM, SHORT_ARM, TRAVEL, WITHDRAWN, PHOTO_Y, SHUTTLE_TOP, NOTCH_HALF, NOTCH_DEPTH,
                    Linkage, graduations, parts)
from .lever_art import prepare_print
from .lever_pdf import print_book
from .preview import _data_url
from .shutter import SHUTTER_LABELS
from .sleeve_export import _pack


WEB = Path(__file__).with_name("web")


def _path(points, closed=True):
    commands = "L".join(f"{x:.4f} {y:.4f}" for x,y in points)
    return "M"+commands+("Z" if closed else "")


def _shape(part):
    return " ".join(_path(loop) for loop in [part.outline, *part.holes])


def _marks():
    marks = []
    for x, length, pull in graduations():
        marks.append(f'<path d="M{x} 3v{length}" stroke="#746b5c" stroke-width=".25"/>')
        if pull%60 == 0:
            marks.append(f'<text x="{x+1}" y="10.4" font-size="2.65">{pull}</text>')
    return "".join(marks)


def _fragment(art, design, p, pieces, link, compact):
    gx, gy, rx, ry = design.lens
    # The compact JPEG affects only the fixed camera body. Print columns keep their
    # source samples even in the inline proof, where subpixel phase matters.
    face = _data_url(art.face.reduce(2), "JPEG") if compact else _data_url(art.face, "WEBP")
    model = {
        "pivot":link.pivot, "longArm":LONG_ARM, "shortArm":SHORT_ARM, "travel":TRAVEL,
        "withdrawn":WITHDRAWN, "stroke":link.stroke, "limit":link.limit,
        "track":[[round(x,7),round(y,7)] for x,y in link.track],
        "outputHome":link.pins(-link.limit)[1][0], "slit":p.slit_width_mm,
        "spring":pieces["spring"].outline, "springTipY":max(y for _,y in pieces["spring"].outline),
        "shuttleTop":SHUTTLE_TOP, "notchDepth":NOTCH_DEPTH, "notchHalf":NOTCH_HALF,
        "labels":SHUTTER_LABELS,
    }
    ticks = "".join(
        f'<span style="left:{d/WITHDRAWN*100:.4f}%">{int(d)}<small>{label}</small></span>'
        for d,label in zip(range(0,181,60),SHUTTER_LABELS))
    # A geometric reference circle is visible only when inspecting the linkage.
    glass = [(gx+rx*x,PHOTO_Y+gy+ry*y) for x,y in arc(0,0,1)]
    ix,iy,iw,ih = art.ink_rect
    data = {
        "FACE_PATH":_shape(pieces["face"]), "CARD_PATH":_shape(pieces["card"]),
        "BACK_PATH":_shape(pieces["back"]), "TRACK_PATH":_path(link.track,False),
        "LEVER_GUIDE_HOLE":_path(pieces["lever-guide"].holes[0]),
        "PIVOT":" ".join(map(str,link.pivot)), "CRANK_PATH":_shape(pieces["lever"]),
        "LONG":LONG_ARM, "SHUTTLE_PATH":_shape(pieces["shuttle"]),
        "INK":_data_url(art.ink,"WEBP"), "INK_X":ix, "INK_Y":iy, "INK_W":iw, "INK_H":ih,
        "SPRING_PATH":_shape(pieces["spring"]), "GLASS_PATH":_path(glass),
        "PAPER":"#%02x%02x%02x"%art.face.getpixel((0,0)), "PHOTO":face, "PHOTO_Y":PHOTO_Y,
        "PHOTO_W":art.face.width*p.pixel_mm, "PHOTO_H":art.face.height*p.pixel_mm,
        "MARKS":_marks(), "TICKS":ticks, "WITHDRAWN":int(WITHDRAWN),
        "MODEL":json.dumps(model,ensure_ascii=False,separators=(",",":")),
        "CONTROLLER":(WEB/"lever.js").read_text(encoding="utf-8"),
    }
    template = (WEB/"lever-fragment.html").read_text(encoding="utf-8")
    return re.sub(r"__([A-Z_]+)__", lambda match:str(data[match[1]]), template)


def export_lever_sleeve(outdir, p, design, frames, title):
    link = Linkage((p.frame_count-1)*p.slit_width_mm)
    pieces = parts(p,design,link)
    art = prepare_print(p,design,frames)
    pdf = outdir/"print-kit.pdf"
    print_book(pdf,p,art,pieces,link)
    paths = {"print_pdf":pdf}
    for name, piece in pieces.items():
        path = outdir/f"camera-lever-{name}.svg"
        _cut_svg(path,piece)
        paths[name+"_cut"] = path
    paths = _pack(outdir,paths)
    fragment = _fragment(art,design,p,pieces,link,compact=True)
    if len(fragment.encode()) > 1_000_000:
        raise ValueError("Compact camera exceeds the 1 MB inline limit")
    paths["printed_layers"] = outdir/"lever-sleeve-layers.html"
    paths["printed_layers"].write_text(fragment,encoding="utf-8")
    template = (WEB/"lever-page.html").read_text(encoding="utf-8")
    page = template.replace("__TITLE__",escape(title)).replace("__FONT__",
        base64.b64encode((WEB/"instrument-sans.woff").read_bytes()).decode())
    paths["preview"] = outdir/"preview.html"
    paths["preview"].write_text(page.replace("__CAMERA__",_fragment(art,design,p,pieces,link,False)),encoding="utf-8")
    geometry = {
        "parts":list(pieces), "drive":"open-ended-cam-slot-and-bell-crank",
        "hand_positions_mm":[0,60,120,180], "optical_positions_mm":[round(i*p.slit_width_mm,4) for i in range(4)],
        "mechanism_stroke_mm":TRAVEL, "card_clear_mm":WITHDRAWN, "grid_pitch_mm":p.period_mm,
        "slit_width_mm":p.slit_width_mm, "slit_count":len(pieces["face"].holes),
        "pivot_mm":link.pivot, "lever_arms_mm":[LONG_ARM,SHORT_ARM],
        "fixed_lens_mm":[design.lens[0],design.lens[1]+PHOTO_Y,*design.lens[2:]],
        "housing_bounds_mm":[-4,-3,186,103], "moving_print_mm":art.ink_rect,
        "retention":"two notches / fixed cantilever spring",
    }
    return paths,geometry
