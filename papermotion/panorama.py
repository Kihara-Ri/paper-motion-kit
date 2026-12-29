"""Full-length prints. The sleeve mouth reads each successive column just once."""
import math

import numpy as np
from PIL import Image, ImageColor

from .stock_art import Drawing, Specimen, _bloom, _colors, _coordinates, butterfly


def _reframe(image, p, source, target, scale):
    """Place a point on the original photo/illustration at a point on the print."""
    a = 1 / scale
    dx, dy = [(s - t*a)/p.pixel_mm for s, t in zip(source, target)]
    return image.transform(p.canvas_px, Image.Transform.AFFINE, (a, 0, dx, 0, a, dy),
                           Image.Resampling.BICUBIC, fillcolor=image.getpixel((0, 0)))


def _camera_with_hidden_iris(p, photo, source_lens):
    """Compose the original bloom inside the glass, under the stock's solid top margin."""
    sx, sy, source_rx, source_ry = source_lens
    rx = .211*p.insert_height_mm
    ry = rx*source_ry/source_rx
    cx, cy = rx+1, ry+3.5
    image = _reframe(photo, p, (sx,sy), (cx,cy), rx/source_rx)
    # Lay the head of the original upright iris in the solid rim. Give the lower
    # foliage the remaining height. Map each horizontal chord rim to rim.
    x0,y0 = (math.floor(v/p.pixel_mm) for v in (cx-rx,cy-ry))
    x1,y1 = (math.ceil(v/p.pixel_mm) for v in (cx+rx,cy+ry))
    y,x = np.mgrid[y0:y1,x0:x1]
    dx = ((x+.5)*p.pixel_mm-cx)/rx
    dy = ((y+.5)*p.pixel_mm-cy)/ry
    rows = np.linspace(0,1,1025)
    petal_bottom = (p.window_mm[1]-1.8-(cy-ry))/(2*ry)
    if petal_bottom <= 0:
        raise ValueError("The top solid margin must cover the printed flower head")
    scale = min(1,petal_bottom/.60)
    destination = scale*rows + (1-scale)*(np.maximum(rows-.60,0)/.40)**2
    src_y = 2*np.interp((dy+1)/2,destination,rows)-1
    chord = np.sqrt(np.maximum(1-dy*dy,.00001))
    ux = np.clip(dx/chord,-1,1)
    src_x = np.sqrt(np.maximum(1-src_y*src_y,0))*np.tanh(1.30*ux)/np.tanh(1.30)
    # Keep the original engraved rim in place. Its lettering and black edge
    # belong to the barrel and must not be carried into the remapped glass.
    inside = np.minimum(1,.92/np.maximum(.001,np.hypot(src_x,src_y)))
    src_x,src_y = src_x*inside,src_y*inside
    # The camera body is unwarped. Interpolate the source pixels only in the glass.
    u = np.clip((sx+source_rx*src_x)/p.pixel_mm-.5,0,photo.width-1.001)
    v = np.clip((sy+source_ry*src_y)/p.pixel_mm-.5,0,photo.height-1.001)
    i,j = u.astype(int),v.astype(int)
    du,dv = (u-i)[...,None],(v-j)[...,None]
    pixels = np.asarray(photo)
    mapped = ((1-dv)*((1-du)*pixels[j,i]+du*pixels[j,i+1])
              +dv*((1-du)*pixels[j+1,i]+du*pixels[j+1,i+1]))
    alpha = np.clip((.966-np.hypot(dx,dy))/.052,0,1)[...,None]
    patch = np.asarray(image.crop((x0,y0,x1,y1)))
    image.paste(Image.fromarray(np.rint(patch*(1-alpha)+mapped*alpha).astype(np.uint8)),(x0,y0))
    return image


def camera_print(p, photo, source_lens):
    x, y = _coordinates(p)
    w, h = p.insert_width_mm, p.insert_height_mm
    # The rightmost millimetre exits first. The mouth advances from t=0 to 1.
    t = np.clip(1-x/w, 0, 1)
    top = 1.1 + (.51*h-.35-1.1)*(1-t)**1.65
    bottom = .51*h+.35 + .445*h*(.75*t+.25*t*t*(3-2*t))
    distance = np.maximum(top-y, y-bottom)
    # Two engraved blade edges bound the light from the leading tip to the tail.
    brushed = .16 + .42*np.clip(distance/(h*.40), 0, 1) + .12*t
    outside = _colors("#202527", "#747878", brushed)
    for band in (.21, .53, .79):
        margin = np.where(y<top,top,h-bottom)
        seam = np.abs(distance-margin*band-2*np.sin(x/w*2.8+band))
        outside[seam < .20] = (104, 105, 100)
    lit = _colors("#e3b779", "#fff1d6", .32+.62*np.clip(-distance/((bottom-top)*.5),0,1))
    glass = _camera_with_hidden_iris(p,photo,source_lens)
    blend = np.clip((.52*w-x)/(.22*w), 0, 1)
    blend = (blend*blend*(3-2*blend))[...,None]
    lit = np.rint(lit*(1-blend) + np.asarray(glass)*blend).astype(np.uint8)
    pixels = np.where((distance <= 0)[...,None], lit, outside)
    # Thin brass edges make the growing opening readable at the physical mouth.
    pixels[np.abs(distance) <= .33] = (211, 160, 83)
    return Image.fromarray(pixels)


def blink_print(p):
    x, y = _coordinates(p)
    w, h = p.insert_width_mm, p.insert_height_mm
    t = np.clip(x/w, 0, 1)
    gap = .25 + .245*h*(.5+.5*np.cos(2*math.pi*t))
    centre = h*(.49+.055*np.sin(t*math.pi))
    rel = y-centre
    paper = _colors("#ede1cc", "#faf1db", .38+.55*(1-y/h)+0*x)
    white = np.array(ImageColor.getrgb("#fffae6"))
    dx = np.minimum(x,w-x) - 11
    r = np.hypot(dx,rel)
    spokes = .5+.5*np.sin(23*np.arctan2(rel,dx)+r*.19)
    pupil = _colors("#254e4d", "#78a999", np.clip(r/20,0,1)*(.35+.65*spokes))
    iris = np.where((r<17.7)[...,None],pupil,white)
    iris[(r < 6.7) | ((r>16.3)&(r<17.7))] = (30, 48, 49)
    iris[(dx+3.5)**2+(rel+5)**2<6.3] = (255, 248, 217)
    paper = np.where((np.abs(rel)<gap)[...,None], iris, paper).astype(np.uint8)
    paper[np.abs(np.abs(rel)-gap) < .9] = (38, 44, 48)
    paper[np.abs(rel+gap+5+.022*x) < .38] = (151, 94, 67)
    return Image.fromarray(paper)


def butterfly_print(p):
    # One life-size drawing spans the trim. The mouth crosses the first wing,
    # thorax and opposite wing on the same outward stroke.
    centre = (p.insert_width_mm/2, p.insert_height_mm/2)
    return _reframe(butterfly(p, True), p, (89.5, 49), centre, p.insert_width_mm/126)


def pulse_print(p):
    image = Image.new("RGB", p.canvas_px, "#f4e7d9")
    w, h = p.insert_width_mm, p.insert_height_mm
    d = Drawing(image, p.pixel_mm, (w, h*.54), (-w/179, h/97))
    d.path((0,0), (12,0,17,1,23,-1), (31,-2,33,-9,41,-9),
           (49,-9,49,0,60,0), (68,0,72,1,76,6), (83,-35),
           (89,23), (96,-2), (103,0,107,0,112,-1),
           (121,-2,126,-15,136,-14), (149,-13,150,0,165,0),
           (174,0,177,-1,179,-2), stroke="#812f4d", width=1.45)
    d.path((0,2.7),(16,3,19,3,24,1.4),stroke="#c68c7b",width=.39)
    d.path((116,2),(124,1,129,-10,136,-10),(145,-10,150,3,160,3),
           stroke="#c68c7b",width=.45)
    return image


def glint_print(p):
    x, y = _coordinates(p)
    h, w = p.insert_height_mm, p.insert_width_mm
    t = np.clip(1-x/w,0,1)
    line = h*(.11+.78*t)
    distance = (y-line)/h
    light = .10+.85*np.exp(-(distance/.071)**2)+.18*np.exp(-((distance-.10)/.19)**2)
    glass = _colors("#152c41", "#cfecdb", light)
    glass[np.abs(distance+.115)<.0035] = (83, 147, 157)
    glass[np.abs(distance-.152)<.0025] = (96, 150, 151)
    return Image.fromarray(glass)


def lake_print(p):
    x,y = _coordinates(p)
    w,h = p.insert_width_mm,p.insert_height_mm
    t = np.clip(1-x/w,0,1)
    surface = h*(.80-.62*(.65*t+.35*t*t*(3-2*t)))
    sky = _colors("#f2c49c","#fae7c6",.80*y/h + 0*x)
    sun = ((x-w*.69)**2+(y-h*.30)**2) < (h*.115)**2
    sky[sun] = (209, 112, 74)
    depth = (y-surface)/h
    water = _colors("#8bbcb4","#285968",np.clip(depth*2.2,0,1))
    pixels = np.where((y>=surface)[...,None],water,sky)
    pixels[np.abs(y-surface)<.46] = (247, 224, 166)
    for level,span in [(.083,.015),(.18,.024),(.31,.031)]:
        line = depth-level-span*np.sin(4.4*t+level)
        pixels[np.abs(line)<.0032] = (155, 197, 185)
    image = Image.fromarray(pixels)
    d = Drawing(image,p.pixel_mm,(w*.60,h*.85))
    d.path((-6,0),(6,0),(3,2),(-4,2),fill="#293e41")
    d.path((0,-1),(0,-14),(-5,-1),fill="#fff5dd",stroke="#4e574b",width=.28)
    d.path((.8,-12),(.8,-1),(4.5,-1),fill="#d9956a")
    return image


def flower_print(p):
    w,h = p.insert_width_mm,p.insert_height_mm
    image = Image.new("RGB",p.canvas_px,"#f5eddb")
    d = Drawing(image,p.pixel_mm,scale=(w/179,h/97))
    d.path((179,76),(155,73,136,54,115,59),(91,64,71,78,53,64),
           (38,53,24,61,19,44),stroke="#4c6958",width=1.1)
    for start, tip, back in [
        ((157,70),(140,42),(154,56)), ((140,63),(114,82),(133,77)),
        ((119,59),(92,31),(112,45)), ((88,66),(61,84),(75,81)),
        ((67,70),(48,38),(64,50)), ((39,58),(28,78),(35,73)),
        ((28,54),(8,63),(16,65))]:
        sx,sy=start; tx,ty=tip; bx,by=back
        d.path(start,(sx-5,sy+(ty-sy)*.55,tx+3,ty+4,tx,ty),
               (bx,by,sx-2,sy+2,sx,sy),fill="#7a9068",stroke="#677c5c",width=.26)
    flower = Drawing(image,p.pixel_mm,(w*.104,h*.467),(w/104,h/48))
    _bloom(flower,2)
    return image


def make_panoramas(p, photo, source_lens):
    """All seven sheets read from the right trim to the left trim at the mouth."""
    focus = (p.sleeve.width_mm, p.sleeve.height_mm/2, 63, p.insert_height_mm/2)
    prints = [
        ("shutter", "镜头露花", camera_print(p,photo,source_lens),
         "沿套口看两道金边从一线张开，纸尾的大镜头带着整朵鸢尾花移出。"),
        ("blink", "眨一次眼", blink_print(p),
         "看套口处的上下眼睑，拉到中间合拢，继续向外抽会重新睁开。"),
        ("butterfly", "双翼展开", butterfly_print(p),
         "第一侧翅尖先出来，抽过中间的蝶身，另一侧翅膀一直展开到纸尾。"),
        ("heart", "一次心跳", pulse_print(p),
         "套口沿纸面描出一次心跳，经过主峰和回落后，纸尾的线回到平处。"),
        ("glint", "一道反光", glint_print(p),
         "看套口处的亮带，从卡片的上沿一路扫向下沿。"),
        ("water", "潮水上涨", lake_print(p),
         "看套口处的水线，从低处一路涨到高处，日落和帆船随纸移出。"),
        ("bloom", "花枝长出", flower_print(p),
         "顺着同一根花茎往外抽，叶片逐片出现，纸尾露出盛开的鸢尾。"),
    ]
    return [Specimen(key,title,"panorama",ink,focus,0,(),note)
            for key,title,ink,note in prints]
