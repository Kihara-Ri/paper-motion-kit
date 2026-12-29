"""Registered barrier layers. Distances in mm, angles clockwise on paper."""
import ast
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ASSETS = Path(__file__).with_name("studio")
PRESET = json.loads((ASSETS / "preset.json").read_text())
SAMPLES = ("train", "snow", "whale", "sumo")
CARDS = json.loads((ASSETS / "cards/cards.json").read_text())
FUNCTIONS = {name: getattr(np, name) for name in
             ("sin", "cos", "abs", "sqrt", "floor", "arcsin", "exp")}
OPS = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply,
       ast.Div: np.divide, ast.Pow: np.power}


def expression(text):
    """Small numeric grammar only. No Python evaluation or attributes."""
    if not isinstance(text, str) or len(text) > 150:
        raise ValueError("公式最多 150 个字符")
    try:
        tree = ast.parse(text.strip().replace("^", "**"), mode="eval").body
    except (SyntaxError, ValueError):
        raise ValueError("请检查函数括号和乘号") from None
    if len(list(ast.walk(tree))) > 64:
        raise ValueError("公式过长")

    def calc(n, x):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id in ("x", "pi"):
            return x if n.id == "x" else math.pi
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -calc(n.operand, x)
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](calc(n.left, x), calc(n.right, x))
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and n.func.id in FUNCTIONS and len(n.args) == 1 and not n.keywords):
            return FUNCTIONS[n.func.id](calc(n.args[0], x))
        raise ValueError("只接受 x、pi、算术和支持的单参数函数")

    with np.errstate(all="ignore"):
        values = np.broadcast_to(calc(tree, np.linspace(0, 1, 8193)), (8193,))
    if not np.isfinite(values).all() or abs(values).max() > 100:
        raise ValueError("函数在 [0,1] 上必须有限，绝对值不超过 100")
    return values


MIXES = ("slide-rotate", "rotate-slide", "view-slide", "slide-view",
         "rotate-view", "view-rotate")


def motions(mode):
    if mode == "nested":
        return ("slide", "slide")
    return tuple(mode.split("-"))


def settings(raw):
    if not isinstance(raw, dict):
        raise ValueError("参数格式错误")
    mode = raw.get("mode", "fixed")
    if mode == "fixed":
        shift = raw.get("artShift", 0)
        if type(shift) not in (float, int) or not -.6 <= shift <= .6:
            raise ValueError("画面偏移必须在 ±0.6 mm 内")
        return dict(PRESET, mode=mode, artShift=shift)
    if mode not in ("slide", "rotate", "view", "nested", *MIXES):
        raise ValueError("未知模式")
    s = dict(mode=mode)

    def number(key, default, lo, hi, integer=False):
        v = raw.get(key, default)
        if type(v) not in (float, int) or not lo <= v <= hi or (integer and int(v) != v):
            raise ValueError(f"{key} 范围 {lo} – {hi}")
        s[key] = int(v) if integer else v

    number("width", 145, 40, 180)
    number("height", 105, 40, 115)
    number("count", 3, 2, 8, True)
    number("pitch", 3, 0.6, 20)
    number("opening", .7, .10, 10)
    number("angle", 0, -180, 180)
    number("phase", 0, -10, 10)
    number("cycles", 24, 3, 120, True)
    number("fov", 24, 5, 100)
    number("gap", 6, 0.5, 50)
    number("distance", 400, 100, 3000)
    number("secondPitch", 5, 1, 24)
    number("secondAngle", 90, -180, 180)
    number("secondOpening", 2, .1, 12)
    s.update(dpi=600, formula=raw.get("formula", "0"), secondFormula=raw.get("secondFormula","0"))
    if s["opening"] > s["pitch"]/s["count"] + 1e-9:
        raise ValueError("开口过宽，请减小开口或增大周期")
    if len(motions(mode)) == 2 and s["secondOpening"] > s["secondPitch"]/2:
        raise ValueError("第二层开口不能超过第二周期的一半")
    return s


def dimensions(s, preview):
    density = (9 if preview else s["dpi"]/25.4)
    return tuple(round(s[k]*density) for k in ("width","height"))


def fit(image, size):
    picture = ImageOps.contain(ImageOps.exif_transpose(image).convert("RGBA"), size, Image.Resampling.LANCZOS)
    sheet = Image.new("RGB", size, "white")
    sheet.paste(picture, tuple((a-b)//2 for a,b in zip(size, picture.size)), picture)
    return sheet


def artwork(image, size, s):
    """Inset before shifting all frames identically; never trim an uploaded edge."""
    delta = s.get("artShift", 0)
    if not delta:
        return fit(image, size)
    offset = round(size[0]*delta/s["width"])
    inner = fit(image, (size[0]-2*abs(offset), size[1]))
    sheet = Image.new("RGB", size, "white")
    sheet.paste(inner, (abs(offset)+offset, 0))
    return sheet


def coordinates(s, x, y, curve, second=False):
    w,h = s["width"],s["height"]
    pitch = s["secondPitch" if second else "pitch"]
    if motions(s["mode"])[int(second)] == "rotate":
        radius = np.hypot(x,y) / (min(w,h)/2)
        theta = np.arctan2(y,x)/(2*np.pi)
        # f(x) is the angular offset in sector periods.
        return (theta*s["cycles"] - np.interp(radius, AXIS, curve) - (0 if second else s["phase"])/pitch)
    angle = math.radians(s["secondAngle" if second else "angle"])
    a,b = math.cos(angle),math.sin(angle)
    v = (y*a-x*b)/(abs(b)*w+abs(a)*h)+.5
    offset = np.interp(v, AXIS, curve)
    return (x*a+y*b-offset-(0 if second else s["phase"]))/pitch


AXIS = np.linspace(0,1,8193)


def encode(s, images, preview=False):
    """Build all layers from one physical field, in bounded-height strips."""
    n,mode = s["count"],s["mode"]
    kinds = motions(mode)
    nested = len(kinds)==2
    if len(images) != n*(2 if nested else 1):
        raise ValueError("请按帧数补齐两组或一组画面")
    curve = expression(s["formula"])
    other = expression(s["secondFormula"]) if nested else None
    size = dimensions(s,preview)
    nx,ny = size
    output = np.zeros((ny,nx,3), np.uint8)
    masks = [np.zeros((ny,nx), np.uint8) for _ in range(1+int(nested))]
    # First assign frame indices. Decode only one full-size source at a time.
    ids = np.empty((ny,nx),np.uint8)
    x = ((np.arange(nx)+.5)/nx-.5)*s["width"]
    scale = 1+s["gap"]/s["distance"] if "view" in kinds else 1
    for start in range(0,ny,128):
        rows = slice(start,min(start+128,ny))
        y = ((np.arange(start,rows.stop)[:,None]+.5)/ny-.5)*s["height"]
        # The view mask is the only separated plane. Mechanical masks
        # stay registered to the print, so parallax cannot change their index.
        for j,kind in enumerate(kinds):
            pitch = s["secondPitch" if j else "pitch"]
            slit = s["secondOpening" if j else "opening"]
            f = other if j else curve
            field = coordinates(s,x,y,f,j)
            back = coordinates(s,x/scale,y/scale,f,j) if kind=="view" else field
            count = 2 if j else n
            index = np.floor(back*count+.5).astype(int)%count
            if j:
                ids[rows] += n*index.astype(np.uint8)
            else:
                ids[rows] = index
            clear = abs((field+.5)%1-.5) < slit/(2*pitch)
            if kind=="rotate":
                r = np.hypot(x,y)
                clear &= (r <= min(s["width"],s["height"])/2-1) & (r >= 3)
            masks[j][rows] = (~clear)*255
    for i,im in enumerate(images):
        src = np.asarray(artwork(im,size,s))
        np.copyto(output,src,where=(ids==i)[:,:,None])
    result = {"interlaced":Image.fromarray(output)}
    for i,m in enumerate(masks):
        layer = Image.new("LA", size, 0)
        layer.putalpha(Image.fromarray(m))
        result["mask"+str(i+1)] = layer
    return result
