import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import numpy as np
from PIL import Image
import pymupdf

from papermotion.cli import build
from papermotion.core import Profile, barrier_mask, normalize_insert, simulate
from papermotion.radial import RadialReveal


PROJECT = Path(__file__).resolve().parents[1] / "examples/camera-shutter/wide-slit-radial.json"


class PrintedRadialReveal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        legacy = cls.root / "single-layer"
        legacy.mkdir()
        (legacy / "preview.html").write_text("previous filmstrip preview")
        (legacy / "print-kit.pdf").write_bytes(b"previous filmstrip print")
        cls.manifest = build(PROJECT, cls.root)
        cls.profile = Profile.from_dict(cls.manifest["profile"])
        cls.design = RadialReveal.from_spec(cls.profile, json.loads(PROJECT.read_text())["animation"])
        with Image.open(cls.root/"insert.png") as im:
            cls.ink = im.copy()
        html = (cls.root/"preview.html").read_text()
        cls.data = json.loads(html.split('id="build-data" type="application/json">')[1].split("</script>")[0])

    def test_one_printed_insert_and_five_actual_optical_proofs(self):
        self.assertEqual(self.manifest["production_parts"], ["insert"])
        self.assertEqual(self.data["strokeMm"], 2)
        self.assertEqual(self.data["releaseMm"], self.profile.sleeve.width_mm)
        self.assertEqual(self.data["lensMm"], list(self.design.lens))
        self.assertNotIn("opening", self.data)
        self.assertEqual(len(self.data["face"]["holes"]), 38)
        self.assertIsNone(self.data["front"])
        with Image.open(io.BytesIO(base64.b64decode(self.data["image"].split(",")[1]))) as im:
            np.testing.assert_array_equal(im, self.ink)
        with ZipFile(self.root/"print-pack.zip") as package:
            self.assertEqual(set(package.namelist()), {"print-kit.pdf", "insert-trim.svg"})
        with pymupdf.open(self.root/"print-kit.pdf") as doc:
            self.assertEqual(len(doc), 1)
            page = doc[0]
            arts = page.get_image_info(xrefs=True)
            self.assertEqual(len(arts), 6)
            crops = [simulate(self.ink, self.profile, d).crop(self.design.proof_box(self.profile))
                     for d in (0, .5, 1, 1.5, 2)]
            for art, expected in zip(arts, [self.ink, *crops], strict=True):
                pix = pymupdf.Pixmap(doc, art["xref"])
                rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
                np.testing.assert_array_equal(rgb, expected)
            printed_mm = pymupdf.Rect(arts[0]["bbox"]).width*25.4/72
            self.assertAlmostEqual(printed_mm, self.ink.width*self.profile.pixel_mm, places=4)

    def test_centre_precedes_the_rim_in_the_actual_flower_ink(self):
        # At rest the flower ink lies behind the ribs. Measure how much of
        # that actual printed light reaches the clear slits as the insert moves.
        p = self.profile
        x = (np.arange(self.ink.width)+.5)*p.pixel_mm
        y = (np.arange(self.ink.height)[:,None]+.5)*p.pixel_mm
        cx, cy, rx, ry = self.design.lens
        r = np.hypot((x-cx)/rx, (y-cy)/ry)
        hiding = (x-p.grid_origin_mm) % p.period_mm >= p.slit_width_mm
        luminance = np.asarray(self.ink) @ np.array([.2126, .7152, .0722])
        light = np.maximum(0, luminance-37)
        traces = []
        for inner, outer in [(0, .23), (.45, .60), (.79, .92)]:
            zone = hiding & (r >= inner) & (r < outer)
            samples = []
            for d in np.linspace(0, 2, 41):
                seen = (x+d-p.grid_origin_mm) % p.period_mm < p.slit_width_mm
                samples.append(np.sum(light[seen & zone]))
            self.assertGreater(samples[-1], 10000)
            trace = np.array(samples)/samples[-1]
            self.assertTrue(np.all(np.diff(trace) >= -1e-10))
            traces.append(trace)
        centre, middle, outside = traces
        self.assertGreater(centre[10], outside[10]+.09)
        self.assertGreater(centre[20], middle[20]+.06)
        self.assertGreater(middle[20], outside[20]+.10)
        self.assertGreater(centre[30], outside[30]+.10)
        before = np.asarray(simulate(self.ink, p, 0))
        opaque = np.asarray(barrier_mask(p)) == 255
        for d in (.5, 1, 1.5, 2, 1, 0):
            after = np.asarray(simulate(self.ink, p, d))
            np.testing.assert_array_equal(before[opaque], after[opaque])

    def test_design_stroke_fits_physical_sleeve(self):
        animation = json.loads(PROJECT.read_text())["animation"]
        for changes in ({"stroke_mm": 2.1}, {"stroke_mm": .5}, {"stroke_mm": 0}, {"lens_mm": [80, 10, 15, 8]}):
            with self.assertRaises(ValueError):
                RadialReveal.from_spec(self.profile, animation | changes)

    def test_inline_view_uses_the_same_ink_and_exact_slits(self):
        fragment = (self.root/self.manifest["outputs"]["layer_view"]).read_text()
        self.assertLess(len(fragment.encode()), 1_000_000)
        self.assertEqual(fragment.count("<image "), 1)
        encoded = fragment.split("data:image/webp;base64,", 1)[1].split('"', 1)[0]
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
            np.testing.assert_array_equal(image, self.ink.reduce(2))
        for x, y, w, h in self.data["face"]["holes"]:
            self.assertIn(f"M{x:g} {y:g}h{w:g}v{h:g}h{-w:g}z", fragment)

    def test_existing_single_layer_link_gets_the_same_camera_and_downloads(self):
        alias = self.root / "single-layer"
        for name in [*self.manifest["output_sha256"], "manifest.json"]:
            self.assertEqual((alias/name).read_bytes(), (self.root/name).read_bytes(), name)
        self.assertEqual((alias/"index.html").read_bytes(), (self.root/"preview.html").read_bytes())
        self.assertEqual((alias/"print-proof.html").read_bytes(), (self.root/"preview.html").read_bytes())
        self.assertNotIn("edgePanels", self.data)
        self.assertIn('href="print-kit.pdf"', (alias/"index.html").read_text())
        self.assertNotIn("workshop_guide", self.manifest["outputs"])

    def test_saved_concept_project_builds_the_physical_view_at_both_entries(self):
        spec = json.loads(PROJECT.read_text())
        spec["preview_motion"] = {"type":"single-opening", "blade_grain":"old-texture.png"}
        spec["profile"] = str((PROJECT.parent/spec["profile"]).resolve())
        spec["animation"]["files"] = [str(PROJECT.parent/name) for name in spec["animation"]["files"]]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root/"print-only.json"
            project.write_text(json.dumps(spec))
            (root/"single-layer").mkdir()
            for directory in [root, root/"single-layer"]:
                for name in ["manifest.json","print-proof.html"]:
                    (directory/name).write_bytes((self.root/name).read_bytes())
            manifest = build(project,root)
            self.assertNotIn("preview_motion",manifest)
            for directory in [root, root/"single-layer"]:
                self.assertEqual((directory/"print-proof.html").read_bytes(), (directory/"preview.html").read_bytes())
                self.assertIn('href="print-kit.pdf"', (directory/"preview.html").read_text())

    def test_encoded_art_stays_in_the_big_lens(self):
        p = self.profile
        photo = normalize_insert(PROJECT.parent/"closed-art.webp", p)
        sx, sy, srx, sry = self.design.source_lens
        cx, cy, rx, ry = self.design.lens
        scale_x, scale_y = srx/rx, sry/ry
        matrix = (scale_x, 0, (sx-cx*scale_x)/p.pixel_mm, 0, scale_y, (sy-cy*scale_y)/p.pixel_mm)
        camera = photo.transform(p.canvas_px, Image.Transform.AFFINE, matrix,
                                 resample=Image.Resampling.BICUBIC, fillcolor=photo.getpixel((0,0)))
        x = (np.arange(self.ink.width)+.5)*p.pixel_mm
        y = (np.arange(self.ink.height)[:,None]+.5)*p.pixel_mm
        glass = ((x-cx)/rx)**2+((y-cy)/ry)**2 < 1
        tick = (abs(x-(p.sleeve.width_mm-self.design.stroke)) < .25) & (y >= 5) & (y < 13)
        changed = np.any(np.asarray(self.ink) != np.asarray(camera), axis=2)
        self.assertFalse(np.any(changed & ~glass & ~tick))
        self.assertGreater(np.count_nonzero(changed & glass), np.count_nonzero(glass)*.4)
