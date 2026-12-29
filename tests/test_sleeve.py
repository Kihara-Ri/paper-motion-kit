import hashlib
import json
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from PIL import Image
from reportlab.pdfbase.ttfonts import TTFont

from papermotion.cli import build
from papermotion.core import Profile
from papermotion.sleeve import sleeve_pieces

try:
    import pymupdf
except ImportError:
    pymupdf = None


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "examples/birthday-pull-card/project.json"
PROFILE = ROOT / "profiles/pull-card-180x100.json"
NS = {"s": "http://www.w3.org/2000/svg"}
PT = 72/25.4


class SleeveGeometryTests(unittest.TestCase):
    def setUp(self):
        self.p = Profile.from_dict(json.loads(PROFILE.read_text()))

    def test_folded_aperture_relieves_every_slot_and_both_notches_meet(self):
        p = self.p
        face, net = sleeve_pieces(p)
        left, top = net.folds[1][:2]
        channel = p.insert_height_mm + p.sleeve.guide_play_mm
        ax, ay, aw, ah = net.holes[0]
        # Folded pocket is centred behind the face, and its left edge is flush.
        ax -= left
        ay += (face.height-channel)/2-top
        self.assertEqual((face.width,face.height), (180,100))
        self.assertEqual(len(face.holes),38)
        for x,y,w,h in face.holes:
            self.assertTrue(ax < x < x+w < ax+aw and ay < y < y+h < ay+ah)
            self.assertGreater(x, p.max_pull_mm)
        join, back = (line[1] for line in net.folds[2:4])
        self.assertAlmostEqual(join-top,channel)
        self.assertAlmostEqual(back-join,p.sleeve.fold_gap_mm)
        notches = [op[1:] for op in net.outline if op[0]=="C"]
        self.assertEqual(len(notches),4)
        self.assertAlmostEqual(notches[0][-2],notches[2][-2])
        self.assertAlmostEqual(notches[0][-1]-top, channel-(notches[2][-1]-back))
        for x,y,w,h in net.glue:
            self.assertGreaterEqual(y, back)
            self.assertLessEqual(x+w, net.width)
            self.assertLessEqual(y+h, net.height+1e-8)

    def test_window_edges_clip_slits_without_rephasing(self):
        p = replace(self.p,window_mm=(17.25,17.5,147.5,66))
        slits = sleeve_pieces(p)[0].holes
        self.assertEqual([(x,w) for x,_,w,_ in (slits[0],slits[-1])],[(17.25,.75),(164,.75)])
        self.assertEqual(slits[1][0],20)

    def test_unbuildable_pockets_are_rejected(self):
        p = self.p
        for changes in (dict(width_mm=187), dict(height_mm=96), dict(fold_gap_mm=9),
                        dict(notch_mm=18), dict(guide_play_mm=4)):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                replace(p,sleeve=replace(p.sleeve,**changes))
        with self.assertRaisesRegex(ValueError,"reach every"):
            replace(p,max_pull_mm=1.5)

    def test_embedded_print_font_covers_the_work_order(self):
        font = TTFont("test-print", str(ROOT/"papermotion/fonts/print-sc.ttf"))
        copy = (ROOT/"papermotion/sleeve_export.py").read_text(encoding="utf-8")
        missing = {ch for ch in copy if ord(ch) > 127 and ord(ch) not in font.face.charToGlyph}
        self.assertEqual(missing,set())


class SleeveBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.output = Path(temp.name)
        cls.manifest = build(PROJECT,cls.output)

    def test_handoff_has_matching_parts_and_separate_tool_operations(self):
        out = self.output
        with ZipFile(out/"print-pack.zip") as z:
            self.assertEqual(set(z.namelist()),{"print-kit.pdf","sleeve-pocket.svg",
                                              "sleeve-face-cut.svg","insert-trim.svg"})
            for name in z.namelist():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),self.manifest["output_sha256"][name])
        pocket = ET.parse(out/"sleeve-pocket.svg").getroot()
        self.assertEqual({g.get("id") for g in pocket}, {"CUT","SCORE","GLUE"})
        face = ET.parse(out/"sleeve-face-cut.svg").getroot()
        self.assertEqual((face.get("width"),face.get("height")),("180mm","100mm"))
        self.assertEqual(len(face.findall(".//s:rect", NS)),38)
        self.assertEqual(self.manifest["calibration_status"],"UNVERIFIED_PHYSICAL_SAMPLE")

    @unittest.skipIf(pymupdf is None,"Install the PDF test dependency")
    def test_printed_parts_reveal_both_source_frames_at_physical_offsets(self):
        # Read the actual printed die and insert, independently of the preview.
        with pymupdf.open(self.output/"print-kit.pdf") as doc:
            self.assertEqual(len(doc),4)
            for page in doc:
                self.assertAlmostEqual(page.rect.width/PT,210, places=4)
                self.assertAlmostEqual(page.rect.height/PT,297, places=4)
            vectors = doc[0].get_drawings()
            holes = [d["rect"] for d in vectors if abs(d["rect"].width/PT-2)<.001
                     and abs(d["rect"].height/PT-66)<.001]
            outer = next(d["rect"] for d in vectors if abs(d["rect"].width/PT-180)<.001
                         and abs(d["rect"].height/PT-100)<.001)
            self.assertEqual(len(holes),38)
            def trim_rect(page):
                im = next(img for img in page.get_images(full=True) if img[2:4] == (2148,1164))
                return page.get_image_rects(im[0])[0]
            trim = trim_rect(doc[2])
            self.assertEqual(trim,trim_rect(doc[3]))
            self.assertAlmostEqual(trim.width/PT,179,places=4)
            self.assertAlmostEqual(trim.height/PT,97,places=4)
            self.assertAlmostEqual((trim.x0+trim.x1)/2,doc[2].rect.width/2,places=3)
            # Sample at the file's native 12 pixels/mm for this profile.
            scale = 12/PT
            pix = doc[2].get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
            printed = np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
            px, py = round(trim.x0*scale), round(trim.y0*scale)
            artwork = []
            for name in ("birthday.png","wish.png"):
                with Image.open(PROJECT.parent/name) as src:
                    artwork.append(np.array(src.convert("RGB")))
            xs = np.array([round(((hole.x0+hole.x1)/2-outer.x0)*scale) for hole in holes])
            top = round(((holes[0].y0-outer.y0)/PT-1.5)*12)
            self.assertEqual(top,210)
            for pull, phase in ((0,0),(2,1),(4,0),(10,1),(12,0),(2,1),(0,0)):
                sample_x = xs-pull*12
                visible = printed[py+top:py+top+792, px+sample_x].astype(int)
                target = artwork[phase][top:top+792,sample_x].astype(int)
                other = artwork[1-phase][top:top+792,sample_x].astype(int)
                self.assertLess(np.abs(visible-target).mean(),0.8)
                self.assertGreater(np.abs(visible-other).mean(),20)

    def test_failed_rebuild_preserves_previous_print_pack(self):
        pack = self.output/"print-pack.zip"
        before = pack.read_bytes()
        project = json.loads(PROJECT.read_text())
        project["profile"] = str(PROFILE)
        project["animation"]["files"] = [str(PROJECT.parent/f) for f in project["animation"]["files"]]
        project["back"] = "missing-art.png"
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp)/"project.json"
            bad.write_text(json.dumps(project))
            with self.assertRaises(FileNotFoundError):
                build(bad,self.output)
        self.assertEqual(pack.read_bytes(),before)

    def test_changing_profile_removes_stale_generated_templates_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            build(PROJECT,dest)
            edited = dest/"sleeve-pocket.svg"
            edited.write_text("independently edited template")
            build(ROOT/"examples/iris-flower/project.json",dest)
            self.assertFalse((dest/"print-pack.zip").exists())
            self.assertFalse((dest/"sleeve-face-cut.svg").exists())
            self.assertTrue((dest/"barrier.svg").exists())
            self.assertEqual(edited.read_text(),"independently edited template")


if __name__ == "__main__":
    unittest.main()
