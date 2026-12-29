"""Checks on the actual cut contours of the detachable 180 mm prototype."""
import math
import unittest

import numpy as np
from PIL import Image, ImageDraw

from papermotion import full_stroke as m


def inside(point, polygon):
    x, y = point
    hit = False
    for (x1,y1), (x2,y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (x2-x1)*(y-y1)/(y2-y1):
            hit = not hit
    return hit


def pin_edge(x, y):
    return m.arc(x, y, .5, count=17)


class FullStrokePrototype(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = m.card_parts()

    def test_fixed_sleeve_pin_drives_open_ended_track_in_both_directions(self):
        slider, cover = self.parts["yoke"], self.parts["back"]
        for d in (*range(0, 181, 2), *range(180, -1, -2)):
            x = 180-d
            lift = .1*d
            self.assertAlmostEqual(m.track_y(x)+lift, 24.)
            for px, py in pin_edge(x, 24.):
                self.assertFalse(inside((px, py-lift), slider.outline))
                self.assertFalse(inside((px, py), cover.outline))
            for (gx,gy), guide in zip(m.GUIDES, slider.holes):
                self.assertTrue(all(inside(pt, guide) for pt in pin_edge(gx, gy-lift)))
            ax, ay = m.drive_xy(m.ring_angle(d))
            self.assertAlmostEqual(ay, m.CY-9+lift)
            self.assertTrue(all(inside(pt, slider.holes[2]) for pt in pin_edge(ax, ay-lift)))
            self.assertTrue(all(inside(pt, self.parts["flower"].holes[0]) for pt in pin_edge(ax, ay)))
        # Flanks must enclose the sleeve pin between the two mouths, in solid material.
        for x in range(5, 181):
            self.assertTrue(inside((x, m.track_y(x)-1), slider.outline))
            self.assertTrue(inside((x, m.track_y(x)+1), slider.outline))
        for dx in (-2, -1):
            self.assertFalse(any(inside(pt, slider.outline) for pt in pin_edge(dx, 24-18)))
        # The spring tip is free in each notch but is pushed outward along the travel.
        self.assertFalse(inside((167.2, 49), slider.outline))
        self.assertTrue(inside((167.2, 40), slider.outline))
        self.assertFalse(inside((167.2, 31), slider.outline))

    def test_real_cam_grooves_and_clearance(self):
        ring = self.parts["ring"]
        self.assertEqual(len(ring.holes), 10)
        for distance in range(0, 181, 2):
            angle = m.ring_angle(distance)
            tip = m.scaled(m.iris.about_pivot(m.iris.FOLLOWER, m.leaf_angle(angle)))
            for i,slot in enumerate(ring.holes[:8]):
                px, py = m.rotate(tip, i*math.tau/8-angle)
                self.assertTrue(all(inside(pt, slot) for pt in pin_edge(px, py)))
            self.assertLess(max(math.hypot(*p) for p in m.leaf_at(angle)), 38.1-.4)
        for slot in ring.holes[:8]:
            self.assertTrue(all(m.iris.RING_INNER*m.SCALE+1 < math.hypot(*p) < m.RING_RADIUS-1
                                for p in slot))

    def test_aperture_only_opens_and_finishes_clear(self):
        scale = 12
        half = math.ceil(m.APERTURE * scale) + 2
        yy, xx = np.ogrid[-half:half+1, -half:half+1]
        disk = xx**2 + yy**2 < (m.APERTURE*scale-.7)**2
        previous = None
        samples = {}
        for distance in range(0, 181, 2):
            angle = m.ring_angle(distance)
            mask = Image.new("1", (2*half+1,)*2)
            pen = ImageDraw.Draw(mask)
            for i in range(8):
                poly = [(half+x*scale, half+y*scale) for x,y in m.leaf_at(angle,i)]
                pen.polygon(poly, fill=1)
            exposed = disk & ~np.asarray(mask)
            if previous is not None:
                self.assertLessEqual(np.count_nonzero(previous & ~exposed), 3)
            previous = exposed
            samples[distance] = np.count_nonzero(exposed) / disk.sum()
        self.assertEqual(samples[0], 0)
        self.assertLess(.32, samples[90])
        self.assertLess(samples[90], .42)
        self.assertEqual(samples[180], 1)

