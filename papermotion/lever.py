"""Cut geometry of the stationary-camera sleeve, seen from the front in mm."""
from dataclasses import dataclass
from functools import cached_property
import math

import numpy as np

from .camera import Part, arc, rect, round_slot


TRAVEL = 180.
# The pin leaves the open track at 180 mm. The last 8 mm clear the fixed ear.
WITHDRAWN = 188.
LONG_ARM, SHORT_ARM = 30., 5.05
PIN_RADIUS = .5
PHOTO_Y = 1.5
TOOTH_X, SHUTTLE_TOP = 99., 34.
NOTCH_HALF, NOTCH_DEPTH = 1., .85
BODY_COLOR, INK_COLOR = "#faf3e9", "#383533"
HOUSING = [(-4,-3), (180,-3), (180,35), (186,35), (186,69),
           (180,69), (180,103), (-4,103)]


def graduations():
    """Read these marks where the top edge of the card passes the sleeve mouth."""
    for pull in range(5, int(TRAVEL) + 1, 5):
        yield TRAVEL - pull, 4 if pull % 60 == 0 else 2 if pull % 10 == 0 else 1, pull


def seated_spring(points, slide, stroke):
    distance = min(slide, stroke-slide)
    lip = SHUTTLE_TOP + NOTCH_DEPTH*max(0, 1-distance/NOTCH_HALF)
    lift = max(y for _,y in points) - lip
    return [(x, y-lift*min(1,max(0,(x-80)/17))**2) for x,y in points]


@dataclass(frozen=True)
class Linkage:
    stroke: float

    @property
    def limit(self):
        return math.asin(self.stroke/(2*SHORT_ARM))

    @property
    def pivot(self):
        # At full opening the long pin meets the trailing edge of the pull card.
        return TRAVEL - LONG_ARM*math.cos(self.limit), 52.

    def pins(self, angle):
        x, y = self.pivot
        return ((x+LONG_ARM*math.cos(angle), y+LONG_ARM*math.sin(angle)),
                (x+SHORT_ARM*math.sin(angle), y-SHORT_ARM*math.cos(angle)))

    @cached_property
    def track(self):
        # Trace the follower in the *moving card's* coordinates. Coordinates are
        # sorted by x, starting at the open mouth. The right cap clears the pin at home.
        points = []
        for pull in range(int(TRAVEL), -1, -1):
            angle = math.asin((2*pull/TRAVEL-1)*math.sin(self.limit))
            (x, y), _ = self.pins(angle)
            points.append((x-pull,y))
        x, y = points[-1]
        px, py = points[-2]
        points.append((x+1.5, y+1.5*(y-py)/(x-px)))
        return points

    def slot_y(self, x):
        abscissa, ordinate = zip(*self.track)
        return float(np.interp(x, abscissa, ordinate))

    def solve(self, pull):
        """Seat the long pin on the cut centreline, then read the short pin."""
        lo, hi = -self.limit, self.limit
        if pull <= 0:
            angle = lo
        elif pull >= TRAVEL:
            angle = hi  # The spring retains the open detent after disengagement.
        else:
            for _ in range(32):
                angle = (lo+hi)/2
                (x,y), _ = self.pins(angle)
                if y < self.slot_y(x-pull):
                    lo = angle
                else:
                    hi = angle
            angle = (lo+hi)/2
        _, out = self.pins(angle)
        return angle, out[0]-self.pins(-self.limit)[1][0]


def _pull_card(link):
    outline = [(0,1.5),(179,1.5),(179,34),(189,34),
               *arc(189,39,5,-math.pi/2,0,12),(194,63),
               *arc(189,63,5,0,math.pi/2,12),(179,68),(179,98.5),(0,98.5)]
    half = .68  # 1 mm pin, with side clearance for a cut paper track.
    def lip(x):
        return half + max(0, 1-x/3)*.85
    outline += [(x,y+lip(x)) for x,y in link.track]
    outline += arc(*link.track[-1],half,math.pi/2,-math.pi/2,20)[1:]
    outline += [(x,y-lip(x)) for x,y in reversed(link.track[:-1])]
    return Part(outline, [])


def lens_slits(p, lens):
    cx,_,rx,_ = lens
    for x, width in p.slits_mm():
        left, right = max(x,cx-rx), min(x+width,cx+rx)
        # At the far tangent this grille would leave a 0.01 mm wide offcut.
        if right-left >= p.slit_width_mm / 2:
            yield left, right


def _glass_holes(p, lens):
    cx,cy,rx,ry = lens
    holes = []
    for left, right in lens_slits(p, lens):
        # Keep the ends of each cut on the elliptical inner rim.
        lo, hi = (math.acos(np.clip((v-cx)/rx,-1,1)) for v in (right,left))
        angles = np.linspace(lo,hi,12)
        top = [(cx+rx*math.cos(t),cy-ry*math.sin(t)) for t in angles]
        bottom = [(cx+rx*math.cos(t),cy+ry*math.sin(t)) for t in reversed(angles)]
        holes.append(top+bottom)
    return holes


def parts(p, optics, link):
    cx, cy, rx, ry = optics.lens
    cy += PHOTO_Y
    if ((p.insert_width_mm,p.insert_height_mm,p.frame_count) != (179,97,4)
            or abs(link.stroke-3.03) > .00001
            or cx-rx-link.stroke < 73 or cx+rx > 124 or cy-ry < 35 or cy+ry > 83):
        raise ValueError("The stationary camera die set needs its registered 179 × 97 mm four-frame art")
    spring = [(73,26),(80,26),(80,29.2),(99.4,30.6),(100.2,31.4),
              (100.2,32.8),(TOOTH_X,35.2),(97.8,32.8),(97.8,32.2),
              (79.5,30.9),(79.5,32.3),(73,32.3)]
    top = [(72,SHUTTLE_TOP)]
    for centre in (TOOTH_X-link.stroke,TOOTH_X):
        top += [(centre-NOTCH_HALF,SHUTTLE_TOP), (centre,SHUTTLE_TOP+NOTCH_DEPTH),
                (centre+NOTCH_HALF,SHUTTLE_TOP)]
    shuttle = top+[(125,34),(125,42),(154,42),(154,52),(125,52),(125,84),(72,84)]
    px, py = link.pivot
    short_home = link.pins(-link.limit)[1]
    out_slot = round_slot([(short_home[0],py-SHORT_ARM-.10),
                           (short_home[0],short_home[1]+.10)],.65)
    # Both faces of the lever have pins. Only the corresponding tip passes
    # through each divider. The fixed axle ends flush on the input-card side.
    poses = [link.pins(a) for a in np.linspace(-link.limit,link.limit,65)]
    long_trace, short_trace = zip(*poses)
    crank = [(-2.5,1.7),(-2.5,-SHORT_ARM),*arc(0,-SHORT_ARM,2.5,math.pi,math.tau,16),
             (2.5,-2.0),(LONG_ARM,-2.0),*arc(LONG_ARM,0,2,-math.pi/2,math.pi/2,16),(0,2.5)]
    crank_holes = [arc(0,0,.62,count=34),arc(LONG_ARM,0,.50,count=28),arc(0,-SHORT_ARM,.50,count=28)]
    # This fixed frame guides the two long edges of the printed shuttle. The
    # relief above its notches houses the compliant tooth; only its foot is glued.
    guide = [(71.8,33.8),(71.8,25.3),(101,25.3),(101,33.8),(125.2+link.stroke,33.8),
             (125.2+link.stroke,41.8),(154.2+link.stroke,41.8),(154.2+link.stroke,52.2),
             (125.2+link.stroke,52.2),(125.2+link.stroke,84.2),(71.8,84.2)]
    return {
        "face": Part(HOUSING,_glass_holes(p,(cx,cy,rx,ry))),
        "card": _pull_card(link),
        "back": Part(HOUSING,[]),
        "card-rail": Part([(-4,-3),(180,-3),(180,1.2),(0,1.2),(0,98.8),
                           (180,98.8),(180,103),(-4,103)],[]),
        "deck": Part(HOUSING,[arc(px,py,PIN_RADIUS,count=36),round_slot(long_trace,.94)]),
        "lever-guide": Part(HOUSING,[rect(146,39.2,38,25.6)]),
        "separator": Part(HOUSING,[round_slot(short_trace,.95)]),
        "shuttle-guide": Part(HOUSING,[guide]),
        "shuttle": Part(shuttle,[out_slot]),
        "lever": Part(crank,crank_holes),
        "spring": Part(spring,[]),
    }
