"""Single-sheet kinegrams for the fixed red sleeve. Coordinates are print millimetres."""
import math

import numpy as np
from PIL import Image, ImageColor

from .radial import encode_radial
from .stock_art import Drawing, Specimen, _coordinates


def _printed_phase(x, p):
    # A point at the middle of a stationary slit reads t = pull / pitch.
    # The two physical edges of that slit read t ± slit / (2 * pitch).
    # Keep that phase spread in the artwork, including on wide-slit sleeves.
    return (p.grid_origin_mm + p.slit_width_mm / 2 - x) / p.period_mm


FISH_PAPER = "#fff4d7"
PEARL = "#113981"
PEARL_SPACING = 32.0


def fish_print(p):
    """A feeding fish and a train of pearls travelling left relative to its mouth."""
    w = p.insert_width_mm
    x, y = _coordinates(p)
    phase = _printed_phase(x, p)
    paper = Image.new("RGB", p.canvas_px, FISH_PAPER)
    d = Drawing(paper, p.pixel_mm)
    sea, fin = "#193f59", "#e29639"
    d.path((28, 45), (19, 42, 8, 34, 2, 30), (3, 41, 8, 47, 10, 50),
           (8, 54, 3, 62, 2, 69), (13, 66, 21, 61, 29, 55), (28, 45), fill=sea)
    # The tail still beats in the last occupied slits after the head has left.
    end = math.ceil(30 / p.pixel_mm)
    tip = np.maximum(1 - x[:, :end]/30, 0)**1.4
    shift = np.rint(8*tip*np.sin(math.tau*phase[:, :end])/p.pixel_mm).astype(int)
    tail = np.asarray(paper.crop((0, 0, end, paper.height)))
    rows = np.clip(np.arange(paper.height)[:, None] - shift, 0, paper.height-1)
    paper.paste(Image.fromarray(tail[rows, np.arange(end)]), (0, 0))
    d.path((25, 44), (32, 34, 33, 25, 31, 21), (44, 22, 50, 28, 53, 37), fill=fin)
    d.path((34, 62), (34, 69, 39, 75, 48, 76), (47, 71, 49, 65, 55, 61), fill=fin)
    d.path((19, 50), (28, 28, 51, 26, 67, 36), (76, 42, 78, 52, 73, 59),
           (59, 76, 31, 71, 19, 50), fill=sea)
    d.path((23, 49), (30, 39, 40, 35, 49, 35), (41, 41, 38, 47, 38, 55),
           (34, 51, 29, 49, 23, 49), fill="#387c83")
    d.path((43, 53), (39, 56, 34, 57, 31, 55), (32, 63, 39, 65, 43, 64), fill=fin)
    d.path((48, 36), (44, 42, 44, 47, 46, 50), stroke="#9ac6b2", width=.95)
    d.oval(57, 39.5, 4.0, 4.0, FISH_PAPER)
    d.oval(58, 39.6, 1.9, 1.9, "#142b3c")
    # A few fine horizontal lines remain recognizable on the extracted print.
    for left, right, level in [(8, 36, 84), (41, 91, 84), (101, w-7, 84),
                               (17, 55, 87), (130, w-15, 87)]:
        d.path((left, level), (right, level), stroke="#7bada5", width=.32)
    pixels = np.array(paper)
    # Print each column in the pose that will cross the stationary slit at that
    # phase. Moving the sheet presents successive bead centres to the eye.
    crest = .5 + .5 * np.cos(math.tau * phase)
    jaw = (x > 52) & (y > 51 - (x-52)*(.07 + .62*crest)) & (y < 51 + (x-52)*(.03 + .33*crest))
    pixels[jaw & (x < 78)] = ImageColor.getrgb(FISH_PAPER)
    # Dwell near each of the two clean registers. The half-open sleeve then
    # shows distinct round pearls while intermediate strips carry them left.
    register = np.floor(phase*2 + .5)/2
    between = (phase - register)*4
    bead_phase = register + .25*np.sign(between)*np.abs(between)**4
    offset = (x - 70 + PEARL_SPACING*(bead_phase + .5)) % PEARL_SPACING - PEARL_SPACING/2
    beads = ((offset/6.9)**2 + ((y-51)/7.5)**2 < 1) & ((x >= 76) | (jaw & (x >= 59)))
    pixels[beads] = ImageColor.getrgb(PEARL)
    shine = beads & (((offset+1.9)/1.9)**2 + ((y-48.2)/1.75)**2 < 1)
    pixels[shine] = (162, 209, 224)
    return Image.fromarray(pixels)


WHEELS = ((37, 61), (120, 61))
WHEEL_RADIUS = 21.5
SPOKES = 3


def bicycle_print(p):
    """The same clockwise progression is encoded on the two large tri-spoke wheels."""
    paper, dark, rim, frame = "#f9f1d9", "#183637", "#628b79", "#13847b"
    image = Image.new("RGB", p.canvas_px, paper)
    d = Drawing(image, p.pixel_mm)
    for y, x0, x1 in [(84, 4, 173), (86, 19, 95), (86, 119, 161)]:
        d.path((x0, y), (x1, y), stroke=rim, width=.38)
    for cx, cy in WHEELS:
        d.oval(cx, cy, WHEEL_RADIUS, WHEEL_RADIUS, dark)
        d.oval(cx, cy, 19.4, 19.4, rim)
        d.oval(cx, cy, 18.7, 18.7, paper)
    pixels = np.array(image)
    x, y = _coordinates(p)
    phase = _printed_phase(x, p)
    for cx, cy in WHEELS:
        r = np.hypot(x-cx, y-cy)
        angle = np.arctan2(y-cy, x-cx)
        # Curved broad spokes read across several physical slits. Each carrier
        # cycle advances a spoke into its neighbour's place without reversing.
        spoke = np.cos(SPOKES*angle - math.tau*phase - .75*r/WHEEL_RADIUS)
        pixels[(r <= 19) & (spoke > .12 + .24*r/WHEEL_RADIUS)] = ImageColor.getrgb(dark)
    image = Image.fromarray(pixels)
    d = Drawing(image, p.pixel_mm)
    # Rear triangle, down tube, forks and the crank of a track bicycle.
    d.path((37,61), (63,39), (76,65), (37,61), stroke=frame, width=2.1)
    d.path((63,39), (104,37), (76,65), stroke=frame, width=3.1)
    d.path((103,32), (106,40), (120,61), stroke=frame, width=2.5)
    d.path((98,31), (108,31), (114,31,115,35,111,37), stroke=dark, width=1.8)
    d.path((63,40), (60,33), stroke=dark, width=1.7)
    d.path((54,32), (58,32,64,32,67,30), stroke=dark, width=2.2)
    for cx, cy in WHEELS:
        d.oval(cx, cy, 2.8, 2.8, dark)
        d.oval(cx, cy, 1.1, 1.1, "#f3c05c")
    d.oval(76,65,3.5,3.5,dark)
    d.path((76,65),(82,69),(87,69),stroke=dark,width=1.6)
    # A low racing posture leaves most of both wheel faces uncovered.
    jersey, skin = "#254c68", "#b77240"
    d.path((57,31), (61,25,73,19,86,21), (90,21,94,24,94,27),
           (84,26,77,31,70,35), (65,36,59,35,57,31), fill=jersey)
    d.path((58,29), (63,30,68,32,71,34), (77,35,83,39,86,43),
           (84,46,80,47,77,47), (70,43,64,39,59,37), (56,34,56,32,58,29), fill=dark)
    d.path((85,43), (87,48,82,57,79,63), (79,66,82,66,83,68),
           (79,70,74,67,73,65), (73,63,76,53,77,47), fill=skin)
    d.path((89,22), (93,24,95,28,96,31), (99,32,104,33,109,32),
           (111,32,111,35,108,36), (103,36,96,36,92,35),
           (89,32,86,28,85,26), fill=skin)
    d.oval(95,24.5,4.9,5.8,skin)
    d.path((88,24.5), (86,19.5,92,16.5,98,18.5), (102,19.5,102,21.5,103,22.5),
           (98,22.5,95,23.5,91,26.5), fill=dark)
    d.path((90,21),(94,19.3,98,19.5,100,20.8),stroke="#f5bd55",width=.72)
    d.path((67,25),(71,22.7,75,22,79,21.7),stroke="#f5bd55",width=1.2)
    return image


def make_scanimations(p, frames, radial):
    period = p.period_mm
    return [
        Specimen("fish", "小鱼吞珠", "feed", fish_print(p), (74, 50, 67, 31), period,
                 ("张嘴", "吞珠"), "盯住鱼嘴右边的一颗蓝珠，向右抽纸，它会向左游进嘴里。"),
        Specimen("bicycle", "向前骑行", "rotation", bicycle_print(p), (78, 51, 68, 40), period,
                 ("起点", "轮辐转过"), "向右抽纸，整辆车向前走，两只车轮顺时针转。推回时车轮反转。"),
        Specimen("shutter", "快门露花", "pair", encode_radial(frames, p, radial),
                 (*radial.lens[:2], 25, 25), period, ("闭合", "露花"),
                 "看相机中央的大镜头。拉到约 2 mm 露花，约 4 mm 再闭合。"),
    ]
