"""One picture per sheet: JPEG files for photo lab sizes, for the film you already have.

The card is placed 1:1, centre on centre, and the frames are interleaved on the 300 dpi grid
of the paper itself. Nothing here needs more than NumPy and Pillow, so it also runs in the browser.
"""
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .optics import ASSETS, PRESET, artwork, coordinates, expression

DPI = 300
PX = 25.4/DPI                                   # mm per file pixel
PAPERS = {"KG": (152, 102), "L": (127, 89), "2L": (178, 127), "hagaki": (148, 100), "A4": (297, 210)}
BLEED = 6                                       # the card's two 3 mm borders may fall off the paper
COLOURS = ((231, 37, 37), (0, 118, 234), (255, 202, 0))


def pixels(paper):
    return tuple(round(v/PX) for v in PAPERS[paper])


def fits(paper, scale=1.0):
    return all(p >= PRESET[k]/scale-BLEED for p, k in zip(PAPERS[paper], ("width", "height")))


def stripe_ids(width, pitch):
    """Frame number of every pixel column; frame 1 is centred on the middle of the paper."""
    x = (np.arange(width)+.5-width/2)*PX
    field = coordinates(dict(PRESET, mode="fixed", pitch=pitch), x, np.zeros(width), expression("0"))
    return np.floor(field*3+.5).astype(int) % 3


def place(paper, picture):
    sheet = Image.new("RGB", pixels(paper), "white")
    sheet.paste(picture, ((sheet.width-picture.width)//2, (sheet.height-picture.height)//2))
    return sheet


def sheet(s, images, paper, variant="raster", scale=1.0, frame=0):
    if s["mode"] != "fixed" or len(images) != 3:
        raise ValueError("图片打印只支持现成的膜和三张画")
    if paper not in PAPERS or variant not in ("raster", "static"):
        raise ValueError("没有这种尺寸或版本")
    if not .95 <= scale <= 1.05:
        raise ValueError("横尺实测值应在 95–105 mm 之间")
    card = (s["width"], s["height"])
    if variant == "static":                     # no film: the whole card, as large as the paper allows
        k = min((p-4)/v for p, v in zip(PAPERS[paper], card))
        size = tuple(round(v*k/PX) for v in card)
        return place(paper, artwork(images[frame % 3], size, s))
    if not fits(paper, scale):
        raise ValueError("这个尺寸放不下 145 × 105 mm 的光栅卡。缩小会对不上膜，请换大一号或下载静态版")
    size = tuple(round(v/scale/PX) for v in card)
    frames = [np.asarray(place(paper, artwork(im, size, s))) for im in images]
    out = frames[0].copy()
    ids = stripe_ids(out.shape[1], s["pitch"]/scale)
    for i in (1, 2):
        out[:, ids == i] = frames[i][:, ids == i]
    return Image.fromarray(out)


def calibration(paper, which, scale=1.0):
    """Stripe ladders and rulers, laid out on 152 x 102 mm and centred on the paper."""
    if paper not in PAPERS or paper == "L" or which not in ("A", "B"):
        raise ValueError("校准片需要 KG、はがき或更大的尺寸")
    if not .95 <= scale <= 1.05:
        raise ValueError("横尺实测值应在 95–105 mm 之间")
    mark = PRESET["pitch"] if which == "A" else round(PRESET["pitch"]/scale, 3)
    rows = [1.716+.004*n for n in range(17)] if which == "A" else [mark+.001*n for n in range(-6, 7)]
    w, h = pixels("KG")
    image = np.full((h, w, 3), 255, np.uint8)
    step = 78/len(rows)                         # mm, from 12 to 90 above the bottom edge
    left, right = round(16/PX), round(138/PX)
    for n, pitch in enumerate(rows):
        top = round((12+n*step)/PX)
        band = image[top:top+round((step-.7)/PX), left:right]
        band[:] = np.asarray(COLOURS, np.uint8)[stripe_ids(w, pitch)[left:right]]
    image = Image.fromarray(image)
    draw = ImageDraw.Draw(image)

    def text(x, y, words, size):                # millimetres from the top left
        draw.text((x/PX, y/PX), words, fill=(14, 24, 51), font=ImageFont.load_default(size/PX), anchor="ls")

    def line(x0, y0, x1, y1):
        draw.line((x0/PX, y0/PX, x1/PX, y1/PX), fill="black", width=2)

    text(5, 6.5, f"CAL-{which}  {'coarse' if which == 'A' else 'fine'}   pitch in mm", 3)
    text(5, 10.2, "Slide the film right. Pick the row that turns one colour all at once.", 2.3)
    for n, pitch in enumerate(rows):
        text(4.5, 12+n*step+step*.7, f"{pitch:.3f}"+("<" if abs(pitch-mark) < 1e-6 else ""), 2.2)
    line(26, 95.4, 126, 95.4)
    for t in range(0, 101, 10):
        line(26+t, 95.4-(2 if t in (0, 100) else 1), 26+t, 95.4+(2 if t in (0, 100) else 1))
    text(128, 96.3, "100 mm", 2.2)
    line(145, 20, 145, 90)
    for t in range(0, 71, 10):
        line(145-(2 if t in (0, 70) else 1), 90-t, 145+(2 if t in (0, 70) else 1), 90-t)
    text(143, 18, "70", 2.2)
    return place(paper, image)


def jpeg(image):
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=100, subsampling=0, dpi=(DPI, DPI),
               icc_profile=(ASSETS/"srgb.icc").read_bytes())
    return buf.getvalue()
