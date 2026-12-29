"""Registered artwork for the seven inserts. All drawing coordinates are in print mm."""
from dataclasses import dataclass
import math

import numpy as np
from PIL import Image, ImageColor, ImageDraw

from .camera import bezier
from .core import interlace
from .radial import encode_radial
from .sleeve import reveal_panels


class Drawing:
    """Draw one print in local millimetres, optionally reflected about a wing or stem."""
    def __init__(self, image, pixel_mm, origin=(0, 0), scale=(1, 1)):
        self.image = image
        self.draw = ImageDraw.Draw(image)
        self.px = pixel_mm
        self.ox, self.oy = origin
        self.sx, self.sy = scale

    def point(self, x, y):
        return (round((self.ox + self.sx*x)/self.px), round((self.oy + self.sy*y)/self.px))

    def path(self, start, *segments, fill=None, stroke=None, width=.5):
        points = [start]
        for segment in segments:
            if len(segment) == 2:
                points.append(segment)
            else:
                points.extend(bezier(points[-1], segment[:2], segment[2:4], segment[4:], 24)[1:])
        points = [self.point(*v) for v in points]
        if fill:
            self.draw.polygon(points, fill=fill)
        if stroke:
            self.draw.line(points + ([points[0]] if fill else []), fill=stroke,
                           width=max(1,round(width*abs(self.sy)/self.px)), joint="curve")

    def oval(self, x, y, rx, ry, color):
        x0, y0 = self.point(x-rx,y-ry)
        x1, y1 = self.point(x+rx,y+ry)
        self.draw.ellipse((min(x0,x1),min(y0,y1),max(x0,x1),max(y0,y1)), fill=color)


def eye(p, opened):
    image = Image.new("RGB",p.canvas_px,"#f8e9ce")
    d = Drawing(image,p.pixel_mm,(89,48))
    ink, copper = "#212c35", "#aa5842"
    d.path((-52,-12), (-34,-27,-7,-31,11,-28),(31,-26,45,-22,50,-20),
           (31,-23,9,-24,-3,-22),(-27,-20,-42,-13,-52,-12), fill=ink)
    for x in (-56,56):
        d.path((x-3,2),(x+3,2),stroke=copper,width=.4)
        d.path((x,-1),(x,5),stroke=copper,width=.4)
    if opened:
        d.path((-47,4),(-21,-21,12,-22,46,2),(21,25,-17,28,-47,4), fill=ink)
        d.path((-43,4),(-25,-9,-13,-14,2,-14),(18,-14,33,-4,43,2),
               (17,20,-17,22,-43,4),fill="#fffae8")
        d.oval(0,1,15.6,15.6,ink)
        d.oval(0,1,13.6,13.6,"#39877d")
        for k in range(32):
            a = k*math.tau/32
            d.path((8.5*math.cos(a),1+8.5*math.sin(a)),
                   (12.7*math.cos(a+.10),1+12.7*math.sin(a+.10)),
                   stroke="#a7c0a0" if k%3 else "#1e5c60",width=.42)
        d.oval(-.4,1,7.6,7.6,ink)
        d.oval(-4,-4,2.7,2.7,"#fffae8")
        d.oval(3,5,.95,.95,"#fffae8")
        d.path((-42,2),(-18,-16,5,-19,20,-12),(30,-9,39,-2,46,2),stroke=ink,width=2)
        for x in (-32,-24,-15,16,25,34):
            y = -14+abs(x/35)**2*9
            d.path((x,y),(x+.20*x,y-4.2),stroke=ink,width=1)
        d.path((-35,15),(-12,26,18,25,34,15),stroke=copper,width=.65)
    else:
        d.path((-46,1),(-22,16,12,23,46,0),(20,25,-16,25,-46,1),fill=ink)
        for x in range(-36,37,9):
            y = 16*(1-(x/46)**2)
            d.path((x,y),(x+.12*x,y+5.5),stroke=ink,width=1.2)
        d.path((-36,-3),(-16,5,13,9,32,-4),stroke=copper,width=.7)
    return image


def butterfly(p, spread):
    image = Image.new("RGB",p.canvas_px,"#eef1db")
    dark, amber, satin = "#233638", "#df9b37", "#f1c76a"
    for side in (-1,1):
        d = Drawing(image,p.pixel_mm,(89.5,49),(side*(1 if spread else .24),1))
        # Hindwing sits below the forewing at the common thorax.
        d.path((1,2),(12,-1,32,0,43,10),(46,20,39,31,30,32),
               (20,37,9,27,1,9),fill=dark)
        d.path((4,6),(18,2,30,3,39,11),(43,17,36,27,29,29),
               (19,31,8,22,4,6),fill=amber)
        for end in [(35,11),(37,19),(30,26),(24,28),(16,25)]:
            d.path((4,5),(13,9,19,12,*end),stroke=dark,width=.85)
        d.path((1,4),(4,-6,24,-27,49,-32),(58,-35,65,-31,61,-20),
               (60,-12,55,-4,49,1),(39,10,18,11,1,7),fill=dark)
        d.path((4,4),(15,-10,30,-23,49,-27),(53,-29,56,-26,54,-23),
               (47,-13,40,-5,36,0),(25,7,11,7,4,4),fill=amber)
        d.path((4,3),(17,-8,33,-15,48,-21),(35,-9,22,-3,4,3),fill=satin)
        for end in [(47,-26),(47,-17),(43,-9),(37,-2),(26,6)]:
            d.path((3,4),(14,-1,26,-5,*end),stroke=dark,width=.85)
        for x,y,r in [(55,-27,1.15),(58,-23,1.0),(55,-18,1.4),(53,-13,1.9),
                      (49,-8,1.8),(46,-4,1.55),(42,0,1.24),(38,3,1.03),
                      (41,15,.84),(39,21,1.05),(35,26,1.12),(28,31,.9),(21,30,.77)]:
            d.oval(x,y,r,r*.8,"#fff2c9")
    d = Drawing(image,p.pixel_mm,(89.5,49))
    for side in (-1,1):
        d.path((side*.8,-7),(side*2,-12,side*4,-14,side*6,-16),stroke=dark,width=.52)
        d.oval(side*6,-16,.68,.85,dark)
    d.oval(0,4,2.0,10,dark)
    d.oval(0,-4,2.7,5.4,dark)
    d.oval(0,-8,2.0,2.4,dark)
    for y in (3,6,9):
        d.path((-1,y),(1,y+.2),stroke="#b8a579",width=.35)
    return image


def heart(p, large):
    image = Image.new("RGB",p.canvas_px,"#f7e7db")
    s = 1 if large else .63
    d = Drawing(image,p.pixel_mm,(89.5,49),(s,s))
    d.path((0,28),(-8,21,-35,4,-35,-10),(-35,-29,-12,-35,0,-18),
           (14,-35,35,-29,35,-10),(35,3,11,21,0,28),fill="#552342")
    d.path((-2,22),(-14,15,-30,0,-30,-11),(-29,-23,-16,-28,-7,-20),
           (-16,-13,-14,0,-2,22),fill="#ac516d")
    d.path((-25,-12),(-24,-18,-20,-20,-16,-20),stroke="#ffe1b3",width=2.1)
    d.path((3,20),(14,12,28,1,30,-8),stroke="#d38a8b",width=.7)
    if large:
        for side in (-1,1):
            for x,y,dx,dy in [(42,-9,8,-3),(45,0,9,0),(42,10,7,4)]:
                d.path((side*x,y),(side*(x+dx),y+dy),stroke="#a26a46",width=.8)
    return image


def _coordinates(p):
    w,h = p.canvas_px
    return ((np.arange(w,dtype=np.float32)[None,:]+.5)*p.pixel_mm,
            (np.arange(h,dtype=np.float32)[:,None]+.5)*p.pixel_mm)


def _colors(dark, light, fraction):
    a, b = [np.array(ImageColor.getrgb(color),dtype=np.float32) for color in (dark,light)]
    return np.rint(a+(b-a)*np.clip(fraction,0,1)[...,None]).astype(np.uint8)


def lens_glint(p, camera_front, lens, carrier):
    cx,cy,rx,ry = lens
    x,y = _coordinates(p)
    r = np.hypot((x-cx)/rx,(y-cy)/ry)
    # Slip one cycle across a lens diameter. The actual sleeve samples this printed
    # carrier to produce a broad diagonal band; the bitmap never changes during a pull.
    phase = (x-p.grid_origin_mm+.071*(y-cy))/carrier + .23
    stripes = (.5+.5*np.cos(math.tau*phase))**2
    glass = _colors("#102f42","#b8e8d9",(.17+.74*stripes)*np.clip((1-r)*7,.28,1))
    image = np.array(camera_front)
    image[r<1] = glass[r<1]
    return Image.fromarray(image)


def water(p, carrier):
    image = Image.new("RGB",p.canvas_px,"#f2d6af")
    d=Drawing(image,p.pixel_mm)
    d.oval(123,26,12.3,12.3,"#d87649")
    d.path((0,37),(16,34,24,24,39,26),(54,28,62,40,75,33),
           (94,23,100,17,107,21),(128,22,139,39,155,32),(170,24,175,24,179,27),
           (179,51),(0,51),fill="#a49c8c")
    d.path((0,40),(15,44,28,32,42,35),(59,37,66,44,81,38),
           (105,30,112,37,130,35),(155,28,169,37,179,33),
           (179,50),(0,50),fill="#426168")
    x,y = _coordinates(p)
    depth = y-43
    phase=(x-p.grid_origin_mm)/carrier+.30*np.sin(depth*.20+x*.023)+.13*depth
    stripe=(.5+.5*np.cos(math.tau*phase))**2.3
    reflection=np.exp(-((x-123)/(8+np.maximum(depth,0)*.35))**2)
    ripples = _colors("#194b5b","#c1e1d0",.09+.71*stripe)
    sun = _colors("#32636a","#f7d08b",stripe)
    sea=np.rint(ripples*(1-reflection[...,None])+sun*reflection[...,None]).astype(np.uint8)
    values=np.array(image)
    horizon=43+.65*np.sin(x*.075)
    values[y>=horizon]=sea[y>=horizon]
    image=Image.fromarray(values)
    d=Drawing(image,p.pixel_mm)
    d.path((52,57),(67,57),(64,59),(54,59),fill="#22383e")
    d.path((59.8,55.8),(59.7,40),(53,55.8),fill="#fff3d7",stroke="#3a4640",width=.28)
    d.path((60.7,43.4),(60.7,55.8),(66,55.8),fill="#df9b62")
    for x0,y0 in [(130,15),(136,12.5),(144,16)]:
        d.path((x0-1.8,y0-.45),(x0-.9,y0-.55,x0-.45,y0-.1,x0,y0+.5),
               (x0+.3,y0-.4,x0+1.1,y0-.6,x0+1.8,y0-.6),stroke="#495551",width=.28)
    return image


FLOWERS = [
    {"label":"花苞", "box_mm":[149,1,22,15]},
    {"label":"初开", "box_mm":[82,1,26,15]},
    {"label":"盛开", "box_mm":[7,1,31,15]},
]


def _bloom(d, stage):
    violet, dark, pale = "#7770a2", "#514775", "#b6a7c6"
    if stage == 0:
        d.path((0,0),(-3,-3,-3,-7,-1,-10),(0,-12,2,-11,2,-8),
               (3,-5,2,-2,0,0),fill=violet,stroke=dark,width=.30)
    else:
        for side in (-1,1):
            width = 5.0 if stage==1 else 9.5
            d.path((0,-2),(side*2,-6,side*width,-9,side*width,-5),
                   (side*(width+1),-2,side*(width-2),0,side*1,-1),fill=violet,stroke=dark,width=.26)
            d.path((0,-2),(side*3,-4,side*(width-1),-4,side*width,-5),
                   stroke="#e5be72",width=.5)
        d.path((0,-2),(-2,-5,-5,-10,-3,-12),(-1,-13,0,-12,0,-11),
               (2,-14,5,-12,4,-9),(4,-6,2,-4,0,-2),fill=pale,stroke=dark,width=.27)
        d.path((0,-3),(.4,-7,2,-10,2,-11),stroke=violet,width=.37)
    d.path((0,.5),(-2,-.3,-3,-3,-3.4,-4),(0,-2,1,-2,3,-5),
           (3,-2,2,-.5,0,.5),fill="#65794c")


def botanical(p, panels):
    image = Image.new("RGB",p.canvas_px,"#f5efe0")
    for index, panel in enumerate(panels):
        x,y,w,h=panel.box_mm
        cx, base = x+w/2,y+h-1
        d=Drawing(image,p.pixel_mm,(cx,base))
        # The three flower heads all fit in the opaque upper border. Foliage alone
        # shows through the grille when the card is fully seated.
        lean = (4,-12,12)[index]
        d.path((lean,74),(lean-5,51,1,16,0,0),stroke="#586e4f",width=.92)
        for k,(tip,dy) in enumerate([(-15,22),(13,15),(-9,34),(17,29)]):
            base_x=lean*(.6+k*.11)
            d.path((base_x,72-k*3),(base_x-1,51,tip*.8,dy+10,tip,dy),
                   (tip+6,dy+8,base_x+4,54,base_x,72-k*3),
                   fill=("#526d60","#87936c","#72855e","#9fa476")[k])
            d.path((base_x,67-k*3),(base_x,54,tip+1.5,dy+7,tip,dy+1),
                   stroke="#b5b18b",width=.27)
        _bloom(d,index)
    return image


@dataclass
class Specimen:
    key: str
    title: str
    mode: str
    ink: Image.Image
    focus: tuple
    cycle: float
    labels: tuple
    note: str
    panels: tuple = ()


def make_specimens(p, camera_frames, radial):
    period = p.period_mm
    cards = [Specimen("shutter","相机快门","pair",encode_radial(camera_frames,p,radial),
                      (99.35,57.2,24,24),period,("闭合","露花"),
                      "中央大镜头先露出花心，继续抽动会重新闭合。")]
    for key,name,render,states,focus,labels,note in [
        ("blink","眨眼",eye,(True,False),(89,48,51,28),("睁眼","闭眼"),"眼皮合上再睁开，眉毛和眼角对齐在同一张纸上。"),
        ("butterfly","蝴蝶展翅",butterfly,(False,True),(89.5,49,65,35),("收翅","展翅"),"沿蝶身看两侧翅膀从收拢到展开。"),
        ("heart","心跳",heart,(False,True),(89.5,49,49,33),("收缩","舒张"),"心形由小变大，在下一次对齐时收回。")]:
        frames = [render(p,which) for which in states]
        cards.append(Specimen(key,name,"pair",interlace(frames,p),focus,period,labels,note))
    camera_front = radial.register(camera_frames[1],p)
    glint_pitch = period/(1+period/43)
    water_pitch = period/(1+period/30)
    cards.append(Specimen("glint","镜面反光","moire",lens_glint(p,camera_front,radial.lens,glint_pitch),
                          (99.35,57.2,24,24),glint_pitch,(),"固定竖栅采样镜片上的斜细纹，明暗带横扫镜面。"))
    cards.append(Specimen("water","水面波光","moire",water(p,water_pitch),
                          (93,52,54,24),water_pitch,(),"轻拉时看湖面的反光移动，山、太阳和帆船印在同一页。"))
    panels=tuple(reveal_panels(p,FLOWERS))
    cards.append(Specimen("bloom","花朵逐段展开","edge",botanical(p,panels),
                          (180,10,29,13),0,tuple(panel.label for panel in panels),
                          "看套口上沿，花苞、初开和盛开依次露出，已经露出的花会留在外面。",panels))
    return cards
