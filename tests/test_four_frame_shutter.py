import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image
import pymupdf

from papermotion.cli import build
from papermotion.core import Profile, barrier_mask, normalize_insert, simulate
from papermotion.shutter import CameraRegistration


PROJECT = Path(__file__).resolve().parents[1] / "examples/camera-shutter/project.json"


class PrintedFourFrameShutter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        cls.manifest = build(PROJECT, cls.out)
        cls.p = Profile.from_dict(cls.manifest["profile"])
        spec = json.loads(PROJECT.read_text())["animation"]
        cls.lens = CameraRegistration.from_spec(cls.p, spec)
        cls.flower = np.asarray(cls.lens.register(normalize_insert(PROJECT.parent/spec["artwork"], cls.p), cls.p))
        with Image.open(cls.out/"insert.png") as art:
            cls.ink = art.copy()
        cls.frames = []
        for path in sorted((cls.out/"frames").glob("*.png")):
            with Image.open(path) as art:
                cls.frames.append(np.asarray(art))
        html = (cls.out/"single-layer/index.html").read_text()
        cls.web = json.loads(html.split('id="build-data" type="application/json">')[1].split("</script>")[0])

    def test_pupils_expand_in_the_same_photographed_glass(self):
        p = self.p
        cx, cy, rx, ry = self.lens.lens
        yy, xx = np.ogrid[:self.ink.height, :self.ink.width]
        radius = np.hypot(((xx+.5)*p.pixel_mm-cx)/rx, ((yy+.5)*p.pixel_mm-cy)/ry)
        seen_before = np.zeros(radius.shape, dtype=bool)
        for frame, fraction in zip(self.frames, [0, .10, .50, 1], strict=True):
            np.testing.assert_array_equal(frame[radius>=1], self.flower[radius>=1])
            exposed = np.all(frame == self.flower, axis=2)
            self.assertAlmostEqual(exposed[radius<.99].mean(), fraction, delta=.025)
            self.assertLess(np.mean((seen_before & ~exposed)[radius<.99]), .0005)
            seen_before = exposed
        np.testing.assert_array_equal(self.frames[-1], self.flower)

    def test_slits_select_the_correct_printed_pixels_in_both_directions(self):
        p = self.p
        clear = np.asarray(barrier_mask(p)) == 0
        ys, xs = np.nonzero(clear)
        for phase in (0, 1, 2, 3, 4, 3, 2, 1, 0):
            proof = np.asarray(simulate(self.ink, p, phase*p.slit_width_mm))
            np.testing.assert_array_equal(proof[ys,xs], self.frames[phase%4][ys,xs-phase*p.strip_px])
            self.assertTrue((proof[~clear] == [233,3,4]).all())
        # Half a strip exposes neighbouring slices side-by-side through each slit.
        dx = p.strip_px//2
        proof = np.asarray(simulate(self.ink, p, dx*p.pixel_mm))
        phase = (-p.strip_indices()[xs-dx])%4
        self.assertEqual(set(np.unique(phase)), {0, 1})
        for i in (0, 1):
            y, x = ys[phase==i], xs[phase==i]
            np.testing.assert_array_equal(proof[y,x], self.frames[i][y,x-dx])

    def test_one_registered_print_and_matching_cut_face_at_every_entry(self):
        p, data = self.p, self.web
        self.assertEqual(self.manifest["frame_stops_mm"], [0, 1.01, 2.02, 3.03])
        self.assertEqual(data["frameLabels"], ["闭合","微开","半开","露花"])
        self.assertEqual(data["releaseMm"], 180)
        self.assertEqual(self.manifest["production_parts"], ["slotted-face","guide-pocket","insert"])
        self.assertNotIn("frames", data)
        with Image.open(io.BytesIO(base64.b64decode(data["image"].split(",")[1]))) as im:
            np.testing.assert_array_equal(im, self.ink)
        cut = ET.parse(self.out/"sleeve-face-cut.svg").findall(".//{*}g[@id='CUT']/{*}rect")
        self.assertEqual(len(cut),38)
        holes = [[float(rect.get(attr)) for attr in ("x","y","width","height")] for rect in cut]
        np.testing.assert_allclose(holes, data["face"]["holes"])
        np.testing.assert_allclose(np.diff([h[0] for h in holes]), 4.04)
        np.testing.assert_allclose([h[2] for h in holes], 1.01)
        fragment = (self.out/self.manifest["outputs"]["layer_view"]).read_text()
        self.assertLess(len(fragment.encode()), 1_000_000)
        self.assertEqual(fragment.count("<image "),1)
        with Image.open(io.BytesIO(base64.b64decode(fragment.split("data:image/webp;base64,")[1].split('"')[0]))) as im:
            np.testing.assert_array_equal(im, self.ink.reduce(2))
        for x,y,w,h in holes:
            self.assertIn(f"M{x:g} {y:g}h{w:g}v{h:g}h{-w:g}z", fragment)
        main = (self.out/"preview.html").read_bytes()
        for entry in ("print-proof.html", "single-layer/index.html", "single-layer/preview.html"):
            self.assertEqual(main, (self.out/entry).read_bytes())

    def test_pdf_contains_the_real_ink_and_four_decoded_proofs(self):
        with pymupdf.open(self.out/"print-kit.pdf") as doc:
            self.assertEqual(len(doc), 4)
            art = doc[2].get_image_info(xrefs=True)[0]
            self.assertAlmostEqual(pymupdf.Rect(art["bbox"]).width*25.4/72, self.ink.width*self.p.pixel_mm, places=4)
            expected = [self.ink]
            for d in self.manifest["frame_stops_mm"]:
                expected.append(simulate(self.ink,self.p,d).crop(self.lens.proof_box(self.p,d)))
            for image, target in zip([art, *doc[3].get_image_info(xrefs=True)], expected, strict=True):
                pix = pymupdf.Pixmap(doc, image["xref"])
                rgb = np.frombuffer(pix.samples, np.uint8).reshape(pix.height,pix.width,3)
                np.testing.assert_array_equal(rgb,target)
            for label in self.web["frameLabels"]:
                self.assertIn(label, doc[3].get_text())
