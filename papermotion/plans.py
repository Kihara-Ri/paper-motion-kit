"""Plans sent by an AI: one folder each, holding the settings and every frame.

plan.json is an ordinary studio project, so `papermotion build` can print it too.
"""
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from .optics import ASSETS, CARDS, PRESET, SAMPLES, artwork, motions, settings

ROOT = Path(os.environ.get("PAPER_MOTION_PLANS") or Path(__file__).resolve().parents[1]/"plans")
ID = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{4}")
FRAME = re.compile(r"plans/([0-9]{8}-[0-9]{6}-[0-9a-f]{4})/([0-9]{1,2})\.png")
CUSTOM = ("width", "height", "count", "pitch", "opening", "angle", "phase", "cycles", "fov", "gap", "distance",
          "formula", "secondPitch", "secondAngle", "secondOpening", "secondFormula")
VIEWS = ("clean", "half", "full", "ink", "mask")
SIDE = 1800


def check_settings(raw):
    """Like the page, but say so when a value would silently have no effect."""
    if not isinstance(raw, dict):
        raise ValueError("settings 要写成对象")
    mode = raw.get("mode", "fixed")
    allowed = ("artShift",) if mode == "fixed" else CUSTOM
    for key, value in raw.items():
        if key == "mode" or key in allowed:
            continue
        if mode == "fixed" and key in PRESET:
            if value != PRESET[key]:
                raise ValueError(f"现成的膜 {key} 固定为 {PRESET[key]}，不能改成 {value}。要改就用自己印膜的模式，例如 slide")
            continue
        raise ValueError(f"{mode} 模式没有这个参数：{key}。可用的有 {'、'.join(allowed)}")
    return settings(raw)


def draw_svg(text):
    """macOS draws SVG itself. Links to anything outside the drawing are refused."""
    if not isinstance(text, str) or len(text) > 400_000:
        raise ValueError("每张 SVG 最多 400 KB")
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet|<script|<foreignObject|@import", text, re.I):
        raise ValueError("SVG 里不能有脚本、外部样式或 DOCTYPE")
    for link in re.findall(r"""href\s*=\s*["']\s*([^"']*)|url\(\s*["']?([^)"']*)""", text, re.I):
        if not (link[0] or link[1]).startswith(("#", "data:image/")):
            raise ValueError("SVG 不能引用外部文件或网址")
    root = re.search(r"<svg\b[^>]*>", text)
    box = root and re.search(r"""viewBox\s*=\s*["']\s*([-\d.eE]+)[\s,]+([-\d.eE]+)[\s,]+([\d.eE]+)[\s,]+([\d.eE]+)""", root[0])
    if not box or float(box[3]) <= 0 or float(box[4]) <= 0:
        raise ValueError("SVG 最外层要写 viewBox，例如 0 0 145 105")
    if not shutil.which("sips"):
        raise ValueError("这台电脑不能直接画 SVG，请改传 PNG 文件")
    w, h = float(box[3]), float(box[4])
    k = 1740/max(w, h)
    head = re.sub(r"""\s(width|height)\s*=\s*("[^"]*"|'[^']*')""", "", root[0])
    head = head.replace("<svg", f'<svg width="{round(w*k)}" height="{round(h*k)}"', 1)
    with TemporaryDirectory() as folder:
        source, target = Path(folder)/"a.svg", Path(folder)/"a.png"
        source.write_text(text[:root.start()]+head+text[root.end():], encoding="utf-8")
        try:
            subprocess.run(["sips", "-s", "format", "png", str(source), "--out", str(target)],
                           capture_output=True, timeout=30, check=False)
            with Image.open(target) as im:
                return im.convert("RGBA")
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("这张 SVG 画不出来，检查一下标签有没有写对") from None


def open_picture(source):
    from .workshop import load_image
    path = Path(source).expanduser()
    if not path.is_absolute():
        raise ValueError(f"图片路径要写完整：{source}")
    try:
        if path.suffix.lower() == ".svg":
            return draw_svg(path.read_text(encoding="utf-8"))
        im = load_image(path)
    except (OSError, UnicodeDecodeError, Image.DecompressionBombError):
        raise ValueError(f"打不开这张图：{source}") from None
    im.thumbnail((SIDE, SIDE), Image.Resampling.LANCZOS)
    return im


def built_in(name):
    """Three frames, the title and the film angle of a card on the shelf."""
    card = next((c for c in CARDS if name in (c["no"], c["slug"], c["title"])), None)
    if card is None:
        raise ValueError(f"没有这张卡：{name}")
    return [Image.open(ASSETS/f"cards/{card['no']}-{i}.png").convert("RGBA") for i in range(3)], card


def ground(im):
    """The commonest strong colour near the top edge becomes the table colour."""
    small = im.copy()
    sheet = Image.new("RGB", im.size, "white")
    sheet.paste(small, (0, 0), small)
    sheet = sheet.resize((48, 36)).crop((4, 2, 44, 10))
    seen = {}
    pixels = sheet.load()
    for x in range(40):
        for y in range(8):
            key = tuple(min(255, round(v/24)*24) for v in pixels[x, y])
            if min(key) < 232:
                seen[key] = seen.get(key, 0)+1
    best = max(seen, key=seen.get, default=None)
    return "#%02x%02x%02x" % best if best and seen[best] > 32 else "#D5E0EA"


def gather(raw, cards=None, frames=None, svgs=None):
    """Settings and exactly the pictures they need, from one of three sources."""
    given = [name for name, value in (("cards", cards), ("frames", frames), ("svg", svgs)) if value]
    if len(given) != 1:
        raise ValueError("画面三选一：cards 用现有的卡，frames 用图片文件，svg 直接画")
    layers = len(motions(raw.get("mode", "fixed"))) if isinstance(raw, dict) and isinstance(raw.get("mode", "fixed"), str) else 1
    raw = dict(raw) if isinstance(raw, dict) else raw
    tilt = 0
    names = []
    if cards:
        if len(cards) != layers:
            raise ValueError(f"这个模式要 {layers} 张卡，每组一张")
        s = check_settings(raw)
        images = []
        for name in cards:
            three, card = built_in(name)
            images += [three[i % 3] for i in range(s["count"])]
            names.append(card["title"])
            if s["mode"] == "fixed":
                tilt = card["tilt"]
    else:
        sources = frames or svgs
        if isinstance(raw, dict) and raw.get("mode", "fixed") != "fixed" and "count" not in raw and len(sources) % layers == 0:
            raw["count"] = len(sources)//layers
        s = check_settings(raw)
        need = s["count"]*layers
        if len(sources) != need:
            raise ValueError(f"要正好 {need} 张画，这次给了 {len(sources)} 张")
        images = [open_picture(f) for f in frames] if frames else [draw_svg(t) for t in svgs]
    if sum(im.width*im.height for im in images) > 48_000_000:
        for im in images:
            im.thumbnail((1500, 1500), Image.Resampling.LANCZOS)
    return s, images, tilt, names


def write(path, data):
    part = path.with_suffix(".part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    part.replace(path)


def save(title, note, s, images, tilt=0, view="clean", names=(), replace=None):
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 24:
        raise ValueError("标题写 1 到 24 个字")
    if not isinstance(note, str) or len(note) > 400:
        raise ValueError("说明最多 400 个字")
    if view not in VIEWS:
        raise ValueError("view 只能是 "+"、".join(VIEWS))
    if view == "half" and s["mode"] not in ("fixed", "slide", "nested"):
        raise ValueError("旋转和视差没有盖一半膜的看法")
    if replace is not None:
        read(replace)
    ident = replace or time.strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:4]
    ROOT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".new-", dir=ROOT) as folder:
        stage = Path(folder)/ident
        stage.mkdir()
        files = [f"{i}.png" for i in range(len(images))]
        for im, name in zip(images, files):
            im.save(stage/name)
        plan = dict(schema_version=1, mechanism="studio", id=ident, title=title.strip(), note=note.strip(), view=view,
                    tilt=tilt, names=list(names), created=time.time(), settings=s, frames=files,
                    colors=[ground(images[g*s["count"]]) for g in range(len(motions(s["mode"])))])
        write(stage/"plan.json", plan)
        if replace:
            remove(replace)                              # the earlier version is kept in .removed
        stage.rename(ROOT/ident)
    show(ident)
    return plan


def show(ident):
    write(ROOT/"shown.json", dict(id=read(ident)["id"], stamp=time.time()))


def shown():
    try:
        return json.loads((ROOT/"shown.json").read_text())
    except (OSError, ValueError):
        return None


def read(ident):
    if not isinstance(ident, str) or not ID.fullmatch(ident) or not (ROOT/ident/"plan.json").is_file():
        raise ValueError("没有这套方案")
    return json.loads((ROOT/ident/"plan.json").read_text(encoding="utf-8"))


def every():
    """Newest first."""
    found = []
    for path in ROOT.glob("*/plan.json"):
        if ID.fullmatch(path.parent.name):
            try:
                found.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
    return sorted(found, key=lambda p: -p["created"])


def remove(ident):
    """Moved aside, never erased."""
    read(ident)
    bin_ = ROOT/".removed"
    bin_.mkdir(exist_ok=True)
    (ROOT/ident).rename(bin_/f"{ident}-{uuid.uuid4().hex[:4]}")


def frame_path(name):
    match = FRAME.fullmatch(name.split("?")[0])
    path = match and ROOT/match[1]/f"{match[2]}.png"
    return path if path and path.is_file() else None


def quick_check(s, images):
    """The page's per-frame check without the slow model, plus one picture of what people will see."""
    from .advisor import apertures, diagnostic
    import numpy as np
    size = (round(s["width"]*7), round(s["height"]*7))
    rows, tiles = [], []
    kinds = motions(s["mode"])
    width = 300
    height = round(width*size[1]/size[0])
    for i, (im, (alpha, support)) in enumerate(zip(images, apertures(s, size), strict=True)):
        art = artwork(im, size, s)
        ink = np.asarray(art.convert("L"))
        through = Image.fromarray((ink*alpha).round().astype(np.uint8))
        d = diagnostic(Image.fromarray(ink*support), through, alpha, support, s)
        name = ("AB"[i//s["count"]]+" 组" if len(kinds) == 2 else "")+f"第 {i % s['count']+1} 张"
        row = dict(frame=name, worst_place=d["region"], difference_percent=round(d["peak"]*100, 1))
        if d["blind"] > .05:
            row["problem"] = "有地方被膜一直挡住，把缝放宽或少推一点"
        elif d["peak"] >= .08:
            row["problem"] = ("明暗太接近，拉开前景和背景" if d["span"] < 65 else
                              {"vertical": "竖线太密，加粗竖笔画或拉开间距", "horizontal": "横线两头容易断，加宽短线",
                               "mixed": "细碎形状太小，放大或合并"}[d["detail"]])
        before = images[i-1 if i % s["count"] else i+s["count"]-1]
        if im.size == before.size and im.tobytes() == before.tobytes():
            row["note"] = "和上一张完全一样"
        rows.append(row)
        seen = Image.fromarray((np.asarray(art)*alpha[..., None]).round().astype(np.uint8))
        tiles.append((art.resize((width, height)), seen.resize((width, height), Image.Resampling.BOX)))
    across = min(4, s["count"])
    lines = -(-len(tiles)//across)
    sheet = Image.new("RGB", (across*(width+10)+10, lines*(2*height+34)+4), "#ECEFF4")
    pen = ImageDraw.Draw(sheet)
    for i, (top, bottom) in enumerate(tiles):
        x, y = 10+i % across*(width+10), 4+i//across*(2*height+34)
        pen.text((x, y+4), f"{i+1}   art / through film", fill="#0E1833")
        sheet.paste(top, (x, y+20))
        sheet.paste(bottom, (x, y+24+height))
    return rows, sheet
