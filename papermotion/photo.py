"""One picture per sheet: JPEG files for photo lab sizes, for the film you already have.

The card is placed 1:1, centre on centre, and the frames are interleaved on the 300 dpi grid
of the paper itself. Nothing here needs more than NumPy and Pillow, so it also runs in the browser.
"""
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .optics import ASSETS, PRESET, artwork, coordinates, expression

DPI = 300
PX = 25.4/DPI                                   # mm per file pixel
PAPERS = {"KG": (152, 102), "L": (127, 89), "2L": (178, 127), "hagaki": (148, 100), "A4": (297, 210)}
BLEED = 6                                       # the card's two 3 mm borders may fall off the paper
COLOURS = ((231, 37, 37), (0, 118, 234), (255, 202, 0))


def pixels(paper):
    return tuple(round(v/PX) for v in PAPERS[paper])


def fits(paper, scale=1.0):
    if paper == "hagaki":
        return .85 <= scale <= 1.08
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


def check_scale(paper, scale):
    low, high = (.85, 1.08) if paper == "hagaki" else (.95, 1.05)
    if not low <= scale <= high:
        raise ValueError(f"横尺实测值应在 {low*100:.0f}–{high*100:.0f} mm 之间")


def sheet(s, images, paper, variant="raster", scale=1.0, frame=0):
    if s["mode"] != "fixed" or len(images) != 3:
        raise ValueError("图片打印只支持现成的膜和三张画")
    if paper not in PAPERS or variant not in ("raster", "static"):
        raise ValueError("没有这种尺寸或版本")
    check_scale(paper, scale)
    card = (s["width"], s["height"])
    if paper == "hagaki":
        # Fill postcard canvas from clean source frames BEFORE interlacing.
        # The printer may then scale the entire image: compensate the pitch
        # independently of the artwork. Do not resample an interlaced image.
        size = pixels(paper)
        def full(im):
            if s.get("artShift", 0):
                source = artwork(im, tuple(round(v/PX) for v in card), s)
                return ImageOps.fit(source, size, Image.Resampling.LANCZOS)
            source = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGBA"), size, Image.Resampling.LANCZOS)
            background = Image.new("RGB", size, "white")
            background.paste(source, (0, 0), source)
            return background
        if variant == "static":
            return full(images[frame % 3])
        frames = [np.asarray(full(im)) for im in images]
        out = frames[0].copy()
        ids = stripe_ids(out.shape[1], s["pitch"]/scale)
        for i in (1, 2):
            out[:, ids == i] = frames[i][:, ids == i]
        return Image.fromarray(out)
    if variant == "static":                     # no film: the whole card, as large as the paper allows
        k = min((p-4)/v for p, v in zip(PAPERS[paper], card))
        size = tuple(round(v*k/PX) for v in card)
        return place(paper, artwork(images[frame % 3], size, s))
    k = 1
    if paper == "L":                            # shrink the drawing only; the stripes keep the film's pitch
        k = min(p/v for p, v in zip(PAPERS[paper], card))
    elif not fits(paper, scale):
        raise ValueError("这个尺寸放不下 145 × 105 mm 的光栅卡。缩小会对不上膜，请换大一号或下载静态版")
    size = tuple(round(v*k/scale/PX) for v in card)
    frames = [np.asarray(place(paper, artwork(im, size, s))) for im in images]
    out = frames[0].copy()
    ids = stripe_ids(out.shape[1], s["pitch"]/scale)
    for i in (1, 2):
        out[:, ids == i] = frames[i][:, ids == i]
    return Image.fromarray(out)


def calibration(paper, which, scale=1.0):
    """Stripe ladders and rulers, laid out on 152 x 102 mm (L: on the whole sheet) and centred."""
    if paper not in PAPERS or which not in ("A", "B"):
        raise ValueError("没有这种校准片")
    check_scale(paper, scale)
    mark = PRESET["pitch"] if which == "A" else round(PRESET["pitch"]/scale, 3)
    if paper == "hagaki":
        rows = [1.64+.025*n for n in range(20)] if which == "A" else [mark+.002*n for n in range(-8, 9)]
    else:
        rows = [1.716+.004*n for n in range(17)] if which == "A" else [mark+.001*n for n in range(-6, 7)]
    base = paper if paper in ("L", "hagaki") else "KG"
    W, H = PAPERS[base]
    w, h = pixels(base)
    image = np.full((h, w, 3), 255, np.uint8)
    step = (H-24)/len(rows)                     # mm, between the captions and the ruler
    left, right = round(16/PX), round((W-14)/PX)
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
    x, y = (W-100)/2, H-6.6                     # 100 mm ruler
    line(x, y, x+100, y)
    for t in range(0, 101, 10):
        line(x+t, y-(2 if t in (0, 100) else 1), x+t, y+(2 if t in (0, 100) else 1))
    text(x+102, y+.9, "100 mm", 2.2)
    x, y = W-7, H-12                            # 70 mm ruler, upright
    line(x, y-70, x, y)
    for t in range(0, 71, 10):
        line(x-(2 if t in (0, 70) else 1), y-t, x+(2 if t in (0, 70) else 1), y-t)
    text(x-2, y-72, "70", 2.2)
    return place(paper, image)


def jpeg(image):
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=100, subsampling=0, dpi=(DPI, DPI),
               icc_profile=(ASSETS/"srgb.icc").read_bytes())
    return buf.getvalue()
