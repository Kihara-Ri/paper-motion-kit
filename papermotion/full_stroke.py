"""Bench prototype for a detachable iris insert. All dimensions are mm, viewed from the front."""
import math

from . import camera as iris
from .camera import Part, arc, rect, rotate, round_slot


WIDTH, HEIGHT = 179., 97.
TRAVEL, LIFT = 180., 18.
CX, CY = 99.35, 57.2
APERTURE = 20.2
SCALE = APERTURE / iris.LENS
RING_RADIUS = iris.RING_OUTER * SCALE
DRIVE_RADIUS = iris.DRIVE_RADIUS * SCALE
HALF_TURN = math.asin(LIFT / (2 * DRIVE_RADIUS))
# Slight end overlap and clearance for the physical aperture and cut edges.
CLOSED, OPEN = map(math.radians, (-7.0, 56.2))
MOUTH_Y = 24.
GUIDES = ((36., 46.), (151., 50.))
SLOT_RADIUS = .75                 # Ø1 mm rod in a 1.5 mm slot.
BACK_SPACERS = ((12, 1, 45, 2), (82, 1, 75, 3), (10, 85, 158, 7), (186, 24, 4, 14))
CATCH_Y = 49.


def scaled(point):
    return tuple(v * SCALE for v in point)


def ring_angle(distance):
    """Vertical follower guides and a horizontal output slot determine the ring angle."""
    lift = LIFT * min(1., max(0., distance / TRAVEL))
    return HALF_TURN + math.asin((lift - LIFT / 2) / DRIVE_RADIUS)


def drive_xy(angle):
    dx, dy = rotate((DRIVE_RADIUS, 0), angle - HALF_TURN)
    return CX + dx, CY + dy


def leaf_angle(angle):
    return CLOSED + (OPEN - CLOSED) * angle / (2 * HALF_TURN)


def leaf_at(angle, number=0):
    pose = leaf_angle(angle)
    return [rotate(scaled(iris.about_pivot(p, pose)), number * math.tau / iris.COUNT)
            for p in iris.blade_outline()[0]]


def ring_part():
    # Trace each actual follower in the coordinate system of the rotating ring.
    trace = []
    for i in range(81):
        angle = 2 * HALF_TURN * i / 80
        pin = scaled(iris.about_pivot(iris.FOLLOWER, leaf_angle(angle)))
        trace.append(rotate(pin, -angle))
    slot = round_slot(trace, SLOT_RADIUS)
    holes = [[rotate(p, i * math.tau / iris.COUNT) for p in slot] for i in range(iris.COUNT)]
    holes.extend([arc(0, 0, iris.RING_INNER * SCALE),
                  arc(*rotate((DRIVE_RADIUS, 0), -HALF_TURN), .5)])
    return Part(arc(0, 0, RING_RADIUS), holes)


def card_edge():
    # The printed grip belongs to the rigid insert and carries the short overrun of the track.
    return [(0, 0), (WIDTH, 0), (WIDTH, 15), (187, 15),
            *arc(187, 20, 5, -math.pi/2, 0, 14), (192, 44),
            *arc(187, 44, 5, 0, math.pi/2, 14), (WIDTH, 49), (WIDTH, HEIGHT), (0, HEIGHT)]


def track_y(x):
    return MOUTH_Y - LIFT + LIFT * x / TRAVEL


def open_channel(y_at, radius, flare):
    """Replace a section of a part's left edge, walking from the lower lip to the upper lip."""
    end = TRAVEL + 1
    return [(0, y_at(0) + flare), (4, y_at(4) + radius),
            *arc(end, y_at(end), radius, math.pi/2, -math.pi/2, 26),
            (4, y_at(4) - radius), (0, y_at(0) - flare)]


def yoke_part():
    right = 184.
    edge = [(0, track_y(0)-4), (right, track_y(right)-4), (right, track_y(right)+4),
            (168, track_y(168)+4)]
    # The stationary spring seats in opposite notches at the ends of vertical travel.
    for y in (CATCH_Y-LIFT, CATCH_Y):
        edge.extend([(168, y-1.7), (167, y), (168, y+1.7)])
    edge.extend([(168, 54), (12, 54), (12, track_y(12)+4), (0, track_y(0)+4)])
    edge.extend(open_channel(track_y, SLOT_RADIUS, 1.8))
    holes = [round_slot([(x, y-LIFT), (x, y)], SLOT_RADIUS) for x, y in GUIDES]
    ax, ay = drive_xy(0)
    holes.append(round_slot([(ax, ay), (CX+DRIVE_RADIUS, ay)], SLOT_RADIUS))
    return Part(edge, holes)


def spring_edge():
    # Mount only the foot below y=74. The tip reaches 0.9 mm into the yoke edge.
    return [(167.1, CATCH_Y), (168.7, 47.4), (170.5, 47.4), (170.5, 74),
            (175, 74), (175, 80), (168.7, 80), (168.7, 50.6)]


def sleeve_parts():
    # A 98 mm clear pocket built around the 97 mm insert with 4 mm outside glue lands.
    front = rect(-4, -4.5, 184, 106)
    back = [*front[:2], (180, 17), (186, 17), (186, 31), (180, 31), *front[2:]]
    return Part(front, []), Part(back, [arc(TRAVEL, MOUTH_Y, .5)])


def card_parts():
    face = card_edge()
    straight_back = face + open_channel(lambda x: MOUTH_Y, 1.35, 2.5)
    support = rect(0, 0, WIDTH, HEIGHT)
    apert = arc(CX, CY, APERTURE)
    pivots = [rotate(scaled(iris.PIVOT), i*math.tau/iris.COUNT) for i in range(iris.COUNT)]
    drive_path = [drive_xy(i*2*HALF_TURN/60) for i in range(61)]
    return {
        "face": Part(face, [apert]),
        "flower": Part(face, [round_slot(drive_path, .95), *[arc(x, y, .5) for x,y in GUIDES]]),
        "carrier": Part(support, [arc(CX, CY, APERTURE+.12),
                                  *[arc(CX+x, CY+y, .65) for x,y in pivots]]),
        "blade-guide": Part(support, [arc(CX, CY, 38.1)]),
        "ring-guide": Part(support, [arc(CX, CY, RING_RADIUS+.35)]),
        "ring": ring_part(),
        "blade": Part([scaled(p) for p in iris.blade_outline()[0]],
                      [arc(*scaled(iris.PIVOT), .5), arc(*scaled(iris.FOLLOWER), .5)]),
        "yoke": yoke_part(),
        "spring": Part(spring_edge(), []),
        "back": Part(straight_back, []),
    }
