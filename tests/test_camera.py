"""Physical checks for the printed camera insert and the optional paper-iris mechanism."""
import base64
import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw

from papermotion import camera as g
from papermotion.cli import build
from papermotion.core import Profile, simulate

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/camera-shutter/two-frame.json"


class CameraGeometry(unittest.TestCase):
    def test_drive_and_pin_slots_for_entire_stroke(self):
        slots = g.parts()["drive-ring"].holes
        self.assertEqual(len(slots), g.COUNT+2)
        last_pull = -1
        scale = 20
        # Actual closed cutter contour, independent of how the centre curve is built.
        mask = Image.new("1", (1601,1601))
        ImageDraw.Draw(mask).polygon([((x+40)*scale,(y+40)*scale) for x,y in slots[0]],fill=1)
        for t in np.linspace(0,1,101):
            dx,dy = g.drive_pin(t)
            pull = dx + g.TRAVEL/2
            self.assertGreater(pull,last_pull)
            last_pull = pull
            theta = math.asin((pull-g.TRAVEL/2)/g.DRIVE_RADIUS)+g.HALF_TURN
            follower = g.about_pivot(g.FOLLOWER,g.BLADE_ANGLE*t)
            pin = g.rotate(follower,-theta)
            for a in np.linspace(0,math.tau,16):
                x,y = g.rotate((g.PIN_RADIUS,0),a)
                self.assertTrue(mask.getpixel((round((pin[0]+x+40)*scale),round((pin[1]+y+40)*scale))))
            self.assertGreaterEqual(dy,-g.DRIVE_RADIUS)
            self.assertLessEqual(dy,g.drive_pin(0)[1]+1e-8)
        self.assertAlmostEqual(last_pull,g.TRAVEL)
        self.assertAlmostEqual(g.drive_pin(0)[0],-g.TRAVEL/2)

    def test_leaf_coverage_and_fixed_frame_clearance(self):
        outline = g.parts()["blade"].outline
        scale = 9
        half = math.ceil(g.LENS*scale)
        yy,xx = np.mgrid[-half:half+1,-half:half+1]
        disk = xx**2+yy**2 < (g.LENS*scale-.8)**2
        fractions = []
        previous = None
        for t in np.linspace(0,1,25):
            leaf = [g.about_pivot(p,g.BLADE_ANGLE*t) for p in outline]
            self.assertLess(max(math.hypot(*p) for p in leaf),42.45-.4)
            cover = Image.new("1",(2*half+1,)*2,0)
            for i in range(g.COUNT):
                poly = [g.rotate(p,i*math.tau/g.COUNT) for p in leaf]
                ImageDraw.Draw(cover).polygon([(x*scale+half,y*scale+half) for x,y in poly],fill=1)
            visible = ~np.asarray(cover) & disk
            if previous is not None:
                self.assertLess(np.sum(previous & ~visible)/disk.sum(),.001)
            previous = visible
            fractions.append(visible.sum()/disk.sum())
        self.assertTrue(.005 < fractions[0] < .035)
        self.assertTrue(.38 < fractions[12] < .50)
        self.assertEqual(fractions[-1],1)
        self.assertTrue(all(b>a for a,b in zip(fractions,fractions[1:])))


class ExistingSleeveCameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.manifest = build(EXAMPLE, cls.root)
        cls.profile = Profile.from_dict(cls.manifest["profile"])
        html = (cls.root / "preview.html").read_text()
        raw = html.split('<script id="build-data" type="application/json">', 1)[1].split("</script>", 1)[0]
        cls.preview = json.loads(raw)
        with Image.open(cls.root / "interlaced.png") as image:
            cls.ink = image.copy()

    def test_fixed_grille_and_insert_only_handoff(self):
        data, root = self.preview, self.root
        self.assertEqual(self.manifest["production_parts"], ["insert"])
        self.assertEqual(self.manifest["calibration_status"], "UNVERIFIED_PHYSICAL_SAMPLE")
        self.assertTrue(data["existingSleeve"])
        self.assertIsNone(data["front"])
        self.assertEqual(data["frameCount"], 2)
        self.assertEqual(data["trimMm"], [179, 97])
        self.assertEqual(data["face"]["outline"], "M0 0 L180 0 L180 100 L0 100 Z")
        holes = np.array(data["face"]["holes"])
        self.assertEqual(len(holes), 38)
        np.testing.assert_allclose(holes[:, 0], 14.5 + 4.04 * np.arange(38))
        for column, value in zip(holes.T[1:], (18.8, 2.02, 66.5)):
            np.testing.assert_allclose(column, value)
        encoded = base64.b64decode(data["image"].split(",", 1)[1])
        with Image.open(io.BytesIO(encoded)) as preview_ink:
            np.testing.assert_array_equal(self.ink, preview_ink)
        with ZipFile(root / "print-pack.zip") as archive:
            self.assertEqual(set(archive.namelist()), {"print-kit.pdf", "insert-trim.svg"})
            for name in archive.namelist():
                self.assertEqual(archive.read(name), (root / name).read_bytes())
        trim = ET.parse(root / "insert-trim.svg").getroot()
        self.assertEqual((trim.get("width"), trim.get("height")), ("179mm", "97mm"))

    def test_source_columns_through_photographed_grille(self):
        p = self.profile
        x = (np.arange(self.ink.width) + .5) * p.pixel_mm
        inside = (x >= 14.5) & (x < 166.1)
        phase = (x - 14.5) % 4.04
        slits = np.flatnonzero(inside & (phase < 2.02))
        ribs = np.flatnonzero(inside & (phase >= 2.02))
        rows = slice(210, 969)
        frames = []
        for file in sorted((self.root / "frames").glob("*.png")):
            with Image.open(file) as frame:
                frames.append(np.array(frame))
        # Shared camera body, two genuinely different pictures inside the lens.
        delta = np.abs(frames[1].astype(int) - frames[0])
        different_y, different_x = np.where(delta.max(axis=2) > 1)
        self.assertGreater(different_x.size, 30000)
        self.assertGreater(different_x.min() * p.pixel_mm, 80)
        self.assertLess(different_x.max() * p.pixel_mm, 115)
        self.assertGreater(different_y.min() * p.pixel_mm, 39)
        self.assertLess(different_y.max() * p.pixel_mm, 72)
        for distance, frame in ((0, 0), (2.02, 1), (4.04, 0), (2.02, 1), (0, 0)):
            rendered = np.asarray(simulate(self.ink, p, distance))
            source_x = slits - round(distance / p.pixel_mm)
            np.testing.assert_array_equal(rendered[rows, slits], frames[frame][rows, source_x])
            self.assertTrue(np.all(rendered[rows, ribs] == [233, 3, 4]))
        transition = np.asarray(simulate(self.ink, p, 1.01))
        np.testing.assert_array_equal(transition[rows, slits], np.asarray(self.ink)[rows, slits-12])
        self.assertTrue(np.all(transition[rows, ribs] == [233, 3, 4]))

    def test_one_a4_with_true_scale_ink_trim_and_ruler(self):
        import pymupdf
        pt = 72 / 25.4
        with pymupdf.open(self.root / "print-kit.pdf") as pdf:
            self.assertEqual(len(pdf), 1)
            page = pdf[0]
            self.assertAlmostEqual(page.rect.width / pt, 210, places=4)
            self.assertAlmostEqual(page.rect.height / pt, 297, places=4)
            self.assertIn("抽出 2.02 mm", page.get_text())
            self.assertNotIn("\ufffd", page.get_text())
            art = next(img for img in page.get_image_info(xrefs=True)
                       if (img["width"], img["height"]) == self.ink.size)
            rect = pymupdf.Rect(art["bbox"])
            self.assertAlmostEqual(rect.width / pt, self.ink.width * self.profile.pixel_mm, places=4)
            self.assertAlmostEqual(rect.height / pt, self.ink.height * self.profile.pixel_mm, places=4)
            raster = pymupdf.Pixmap(pdf, art["xref"])
            printed = np.frombuffer(raster.samples, np.uint8).reshape(raster.height, raster.width, 3)
            np.testing.assert_array_equal(printed, self.ink)
            # The small raster overhang is clipped at the physical trim. Read
            # registration from the printed 3 mm crop marks around all four corners.
            lines = [item for draw in page.get_drawings() for item in draw["items"] if item[0] == "l"]
            crop = [(a, b) for _, a, b in lines if abs(abs(a-b) / pt - 3) < .001]
            xs = sorted({round(a.x / pt, 3) for a, b in crop if a.x == b.x})
            ys = sorted({round(a.y / pt, 3) for a, b in crop if a.y == b.y})
            self.assertEqual(xs, [15.5, 194.5])
            self.assertEqual(ys, [48, 145])
            self.assertTrue(any(abs((b.x-a.x) / pt - 50) < .001 for _, a, b in lines))
