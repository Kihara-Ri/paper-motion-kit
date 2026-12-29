"""Millimetre geometry for the camera card, viewed from the front, +Y down."""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from PIL import Image, ImageDraw

WIDTH, HEIGHT = 162.0, 106.8
CENTER = (93.9, 62.82)
LENS = 22.5
COUNT = 8
PIVOT = (27.6, 0.0)           # Coordinates relative to the lens axis, closed blade 0.
FOLLOWER = (25.5, -9.2)      # Off-axis pin on that blade.
BLADE_ANGLE = math.radians(56.5)
DRIVE_RADIUS = 37.5
TRAVEL = 20.0
HALF_TURN = math.asin(TRAVEL / (2 * DRIVE_RADIUS))
RING_INNER, RING_OUTER = 23.8, 40.0
TAB_Y, TAB_HALF, TAB_SHOULDER = 59.4, 4.8, 170.3
TAB_END = TAB_SHOULDER + TAB_HALF
PIN_RADIUS, BEARING_RADIUS, SLOT_RADIUS = .5, .65, .8
TEX_BOX = (-3.6, -19.2, 35.3, 22.5)
# Reference artwork is registered to the trimmed print, excluding desk, caption and tab.
ART_BOX = (62, 44, 1412, 934)
ART_SCALE = WIDTH / (ART_BOX[2] - ART_BOX[0])
GRID = tuple((x - ART_BOX[0]) * ART_SCALE - CENTER[0] for x in
             (669, 688.5, 709, 730, 751.5, 773, 795, 816.8, 838.8,
              860.4, 882.7, 904.5, 926.3, 948, 969.7, 990.6, 1011.6))
GRID_WIDTH = .54


def rotate(point, angle):
    x, y = point
    c, s = math.cos(angle), math.sin(angle)
    return x*c - y*s, x*s + y*c


def about_pivot(point, angle):
    x, y = rotate((point[0] - PIVOT[0], point[1]), angle)
    return x + PIVOT[0], y


def arc(cx, cy, r, start=0, end=math.tau, count=100):
    return [(cx + r*math.cos(t), cy + r*math.sin(t)) for t in np.linspace(start, end, count)]


def rect(x, y, width, height):
    return [(x,y), (x+width,y), (x+width,y+height), (x,y+height)]


def bezier(a, b, c, d, count=15):
    return [tuple((1-t)**3*a[i] + 3*t*(1-t)**2*b[i] + 3*t*t*(1-t)*c[i] + t**3*d[i]
                  for i in (0,1)) for t in np.linspace(0, 1, count)]


def blade_outline():
    # The circular working edge is swept around a fixed pivot. Its neighbours
    # overlap behind it all the way from the small central opening to full clear.
    edge = [(x, -47 + math.sqrt(47.36**2 - (x-18)**2)) for x in np.linspace(-2.9, 24, 52)]
    points = list(edge)
    for p1, p2, end in [
        ((26.2,.7), (28.6,3.6), (30.1,1.0)),
        ((32.0,-2.0), (30.1,-9.8), (27.2,-11)),
        ((22,-13), (18.8,-17.3), (15.6,-18.6)),
        ((10.8,-16.5), (3.6,-9.4), (-2.6,-5.4)),
        ((-3.2,-5), (-3.2,edge[0][1]-.2), edge[0]),
    ]:
        points.extend(bezier(points[-1], p1, p2, end)[1:])
    return points, edge


def cam_center(t):
    """Location of a blade pin in the rotating cam ring's own coordinate system."""
    return rotate(about_pivot(FOLLOWER, BLADE_ANGLE*t), -2*HALF_TURN*t)


def round_slot(points, radius):
    """A closed cutter contour around a traced pin centre, including round ends."""
    points = np.asarray(points)
    delta = np.gradient(points, axis=0)
    normals = np.c_[-delta[:,1], delta[:,0]] / np.linalg.norm(delta, axis=1)[:,None]
    left, right = points + radius*normals, points - radius*normals
    angles = np.arctan2(normals[:,1], normals[:,0])
    return [*map(tuple, left), *arc(*points[-1], radius, angles[-1], angles[-1]-math.pi, 18),
            *map(tuple, right[::-1]), *arc(*points[0], radius, angles[0]-math.pi, angles[0]-2*math.pi, 18)]


def drive_pin(t):
    return rotate((0, -DRIVE_RADIUS), (2*t-1)*HALF_TURN)


def offset(points, x, y):
    return [(px+x, py+y) for px, py in points]


@dataclass
class Part:
    outline: list
    holes: list


def parts():
    cx, cy = CENTER
    outside = rect(0, 0, WIDTH, HEIGHT)
    lens_hole = arc(cx, cy, LENS)
    pivot_holes = [arc(cx+x, cy+y, BEARING_RADIUS, count=36)
                   for x, y in (rotate(PIVOT, i*math.tau/COUNT) for i in range(COUNT))]
    cam = round_slot([cam_center(t) for t in np.linspace(0, 1, 55)], SLOT_RADIUS)
    ring_holes = [[rotate(pt, i*math.tau/COUNT) for pt in cam] for i in range(COUNT)]
    ring_holes += [arc(0,0,RING_INNER), arc(*drive_pin(0),PIN_RADIUS, count=32)]
    lug_x, lug_y = drive_pin(0)
    lug_x += cx
    lug_y += cy
    high_y = cy-DRIVE_RADIUS
    left, top, bottom = lug_x-3.3, high_y-3.0, lug_y+3.0
    inner, outer = 129., 136.
    ty, th = TAB_Y, TAB_HALF
    slider = [(left,top),(outer,top),(outer,ty-th),(TAB_SHOULDER,ty-th),
              *arc(TAB_SHOULDER,ty,th,-math.pi/2,math.pi/2,35)[1:],
              (inner,ty+th),(inner,bottom),(left,bottom)]
    play = .30
    guide = [(0,0),(WIDTH,0),(WIDTH,ty-th-play),(outer+TRAVEL+play,ty-th-play),
             (outer+TRAVEL+play,top-play),(left-play,top-play),(left-play,bottom+play),
             (inner-play,bottom+play),(inner-play,ty+th+play),(WIDTH,ty+th+play),
             (WIDTH,HEIGHT),(0,HEIGHT)]
    return {
        "front": Part(outside, [lens_hole]),
        "back": Part(outside, pivot_holes),
        "blade-spacer": Part(outside, [arc(cx,cy,42.45)]),
        "ring-guide": Part(outside, [arc(cx,cy,RING_OUTER+.4)]),
        "slider-guide": Part(guide, [arc(cx,cy,LENS+.6)]),
        "slider": Part(slider, [round_slot([(lug_x,high_y),(lug_x,lug_y)], SLOT_RADIUS)]),
        "drive-ring": Part(arc(0,0,RING_OUTER), ring_holes),
        "blade": Part(blade_outline()[0], [arc(*PIVOT,PIN_RADIUS,count=32),
                                           arc(*FOLLOWER,PIN_RADIUS,count=32)]),
    }


def registered_art(source, grain):
    if source.size != (1536, 1024):
        raise ValueError("This camera cut template requires the registered 1536 × 1024 artwork")
    face = source.convert("RGB").crop(ART_BOX)
    # The reference already shows ink lines on the botanical image. Separate their
    # narrow columns from the fixed backing so there is only one grille when printed.
    side = round(2*LENS/ART_SCALE)
    centre = tuple(round(v/ART_SCALE) for v in CENTER)
    sx, sy = centre[0]-side//2, centre[1]-side//2
    patch = np.array(face.crop((sx,sy,sx+side,sy+side)))
    for rib in GRID:
        x = int(round((rib+LENS) / ART_SCALE))
        lo, hi = max(0,x-4), min(side-1,x+5)
        start, end = patch[:,lo,:].astype(float), patch[:,hi,:].astype(float)
        for col in range(lo+1, hi):
            t = (col-lo)/(hi-lo)
            patch[:,col,:] = np.rint((1-t)*start + t*end)
    flower = Image.fromarray(patch)
    # A small ivory flower on the botanical print remains visible in the closed pupil.
    draw = ImageDraw.Draw(flower)
    mid = side/2
    for i in range(5):
        a = i*math.tau/5-.5
        shape = [(mid+x/ART_SCALE,mid+y/ART_SCALE) for x,y in
                 (rotate((1.30+1.30*math.cos(t),.85*math.sin(t)),a) for t in np.linspace(0, math.tau, 36))]
        draw.polygon(shape, fill="#f3e3c8", outline="#9b8466", width=1)
    draw.ellipse((mid-3.9,mid-3.9,mid+3.9,mid+3.9), fill="#d4a44c", outline="#927445")
    # Scan the reference's actual paper tab. Its round contour is a separate cut part.
    tab = source.convert("RGB").crop((1420,499,1521,579))
    return face, flower, tab, blade_texture(grain)


def blade_texture(grain):
    x, y, w, h = TEX_BOX
    scale = 18
    height, width = math.ceil(h*scale), math.ceil(w*scale)
    yy, xx = np.mgrid[:height,:width]
    sample = np.asarray(grain.convert("L"), dtype=float)
    noise = sample[yy%sample.shape[0], xx%sample.shape[1]] - sample.mean()
    gx, gy = xx/scale+x, yy/scale+y
    edge_y = -47 + np.sqrt(47.36**2-(gx-18)**2)
    below = np.maximum(0,edge_y-gy)
    # A satin face and polished cut edges keep the overlapping leaves readable
    # behind the grille at the size of the printed card.
    light = 77 + 45*(gx-x)/w + 58*np.exp(-below/4.1) - 24*np.minimum(below/9,1) + .78*noise
    light -= 32*np.clip((7.6-np.hypot(gx,gy))/1.6,0,1)
    light += 35*np.exp(-(below/.19)**2)
    rgb = np.stack((light+4,light+1,light-2),axis=2)
    image = Image.fromarray(np.clip(rgb,0,255).astype('uint8')).convert('RGBA')
    mask = Image.new("L", image.size, 0)
    outline, _ = blade_outline()
    polygon = [((px-x)*scale,(py-y)*scale) for px,py in outline]
    ImageDraw.Draw(mask).polygon(polygon,fill=255)
    ink = ImageDraw.Draw(image)
    ink.line(polygon+[polygon[0]], fill="#363230", width=round(.65*scale), joint="curve")
    ink.line(polygon+[polygon[0]], fill="#cdc6bc", width=round(.34*scale), joint="curve")
    image.putalpha(mask)
    return image
