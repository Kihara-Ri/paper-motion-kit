import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image
import pymupdf

from papermotion.cli import build
from papermotion.core import Profile
from papermotion.sleeve import existing_face, reveal_panels


PROJECT = Path(__file__).resolve().parents[1] / "examples/camera-filmstrip/project.json"


class SingleSheetSequence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.manifest = build(PROJECT, cls.root)
        cls.profile = Profile.from_dict(cls.manifest["profile"])
        html = (cls.root / "preview.html").read_text()
        data = html.split('<script id="build-data" type="application/json">', 1)[1].split("</script>", 1)[0]
        cls.preview = json.loads(data)

    def test_one_static_print_matches_frontend_and_printed_proofs(self):
        self.assertEqual(self.manifest["production_parts"], ["insert"])
        self.assertEqual(self.manifest["mechanism"], "sleeve-edge-reveal")
        self.assertEqual(self.manifest["calibration_status"], "UNVERIFIED_PHYSICAL_SAMPLE")
        self.assertFalse((self.root / "frames").exists())
        with ZipFile(self.root / "print-pack.zip") as pack:
            self.assertEqual(set(pack.namelist()), {"insert-trim.svg", "print-kit.pdf"})
        with Image.open(self.root / "insert.png") as source:
            ink = np.array(source)
        encoded = base64.b64decode(self.preview["image"].split(",", 1)[1])
        with Image.open(io.BytesIO(encoded)) as shown:
            np.testing.assert_array_equal(ink, shown)
        with pymupdf.open(self.root / "print-kit.pdf") as doc:
            self.assertEqual(len(doc), 1)
            arts = doc[0].get_image_info(xrefs=True)
            self.assertEqual(len(arts), 5)
            p = self.profile
            expected = [ink]
            for panel in self.preview["edgePanels"]:
                x, y, w, h = panel["box"]
                x0, y0, x1, y1 = [round(v/p.pixel_mm) for v in (x, y, x+w, y+h)]
                expected.append(ink[y0:y1,x0:x1])
            for art, image in zip(arts, expected, strict=True):
                pix = pymupdf.Pixmap(doc, art["xref"])
                np.testing.assert_array_equal(np.frombuffer(pix.samples, np.uint8).reshape(image.shape), image)
            rect = pymupdf.Rect(arts[0]["bbox"])
            self.assertAlmostEqual(rect.width*25.4/72, ink.shape[1]*p.pixel_mm, places=4)
            self.assertAlmostEqual(rect.height*25.4/72, ink.shape[0]*p.pixel_mm, places=4)

    def test_all_panels_remain_behind_solid_stock_until_they_exit(self):
        p = self.profile
        face = existing_face(p)
        self.assertEqual(len(face.holes), 38)
        rows = self.preview["edgePanels"]
        self.assertEqual([r["pull"] for r in rows], [[8,26],[28,46],[48,66],[68,86]])
        for panel in rows:
            x,y,w,h = panel["box"]
            self.assertLess(y+h+(face.height-p.insert_height_mm)/2, min(s[1] for s in face.holes))
            px = x + (np.arange(180)+.5)*w/180
            begin, end = panel["pull"]
            for d, fraction in ((0,0),(begin,0),((begin+end)/2,.5),(end,1),(end+4.04,1),(184.04,1)):
                self.assertEqual(np.mean(px+d >= face.width), fraction)
        for box in ([10,30,18,12], [94,12,18,12], [170,0,15,12]):
            with self.assertRaises(ValueError):
                reveal_panels(p,[{"label":"panel","box_mm":box}])
