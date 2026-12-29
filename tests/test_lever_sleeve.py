import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

import numpy as np
from PIL import Image
import pymupdf

from papermotion import lever
from papermotion.camera import rotate
from papermotion.cli import build
from papermotion.core import Profile, normalize_insert
from papermotion.lever_art import prepare_print
from papermotion.shutter import CameraRegistration, shutter_frames
from tests.test_full_stroke import inside, pin_edge


PROJECT = Path(__file__).resolve().parents[1]/"examples/camera-shutter/lever-sleeve.json"


class LongPullCamera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.out = Path(work.name)
        manifest = build(PROJECT, cls.out)
        cls.p = Profile.from_dict(manifest["profile"])
        spec = json.loads(PROJECT.read_text())["animation"]
        cls.optics = CameraRegistration.from_spec(cls.p,spec)
        with Image.open(PROJECT.parent/spec["blade_grain"]) as grain:
            cls.frames = shutter_frames(cls.p,cls.optics,normalize_insert(PROJECT.parent/spec["artwork"],cls.p),grain)
        cls.art = prepare_print(cls.p,cls.optics,cls.frames)
        cls.link = lever.Linkage(3.03)
        cls.parts = lever.parts(cls.p,cls.optics,cls.link)

    def test_hardware_clears_actual_cutters_in_both_directions(self):
        parts, link = self.parts, self.link
        axes = self.link.pivot
        recorded = {}
        for pull in [*range(181), *range(180,-1,-1)]:
            angle, displacement = link.solve(pull)
            if pull in recorded:
                self.assertEqual((angle,displacement),recorded[pull])
            recorded[pull] = (angle,displacement)
            (x,y),(ox,oy) = link.pins(angle)
            self.assertAlmostEqual(link.slot_y(x-pull),y,places=7)
            for px, py in pin_edge(x,y):
                self.assertFalse(inside((px-pull,py),parts["card"].outline))
                self.assertTrue(inside((px,py),parts["deck"].holes[1]))
            for px, py in pin_edge(ox,oy):
                self.assertTrue(inside((px,py),parts["separator"].holes[0]))
                self.assertTrue(inside((px-displacement,py),parts["shuttle"].holes[0]))
            for pt in parts["lever"].outline:
                dx,dy = rotate(pt,angle)
                self.assertTrue(inside((axes[0]+dx,axes[1]+dy),parts["lever-guide"].holes[0]))
            for px, py in parts["shuttle"].outline:
                self.assertTrue(inside((px+displacement,py),parts["shuttle-guide"].holes[0]))
            if 0<pull<177:
                for dy in [-1,1]:
                    self.assertTrue(inside((x-pull,y+dy),parts["card"].outline))
        self.assertTrue(all(recorded[i][1]<recorded[i+1][1] for i in range(180)))
        np.testing.assert_allclose([recorded[i][1] for i in (0,60,120,180)],[0,1.01,2.02,3.03],atol=1e-8)

    def test_release_reentry_and_positive_retention(self):
        end_angle,end = self.link.solve(180)
        pin, _ = self.link.pins(end_angle)
        for d in [180.5,184,188,184,180.5]:
            self.assertEqual(self.link.solve(d),(end_angle,end))
            self.assertTrue(all(not inside((px-d,py),self.parts["card"].outline) for px,py in pin_edge(*pin)))
        self.assertGreater(min(x+188 for x,_ in self.parts["card"].outline),max(x for x,_ in self.parts["face"].outline))
        # The single cut is open at the trailing edge and still joined past the capped end.
        self.assertFalse(inside((.1,pin[1]),self.parts["card"].outline))
        self.assertTrue(inside((183,43),self.parts["card"].outline))
        tooth_x,tooth_y = max(self.parts["spring"].outline,key=lambda p:p[1])
        for d in [0,90,180]:
            _,shift = self.link.solve(d)
            top = self.parts["shuttle"].outline
            intersect = []
            u = tooth_x-shift
            for (ax,ay),(bx,by) in zip(top,top[1:]):
                if ax <= u < bx:
                    intersect.append(ay+(by-ay)*(u-ax)/(bx-ax))
            v = min(intersect)
            self.assertAlmostEqual(v,34 if d==90 else 34.85)
            self.assertGreater(tooth_y,v)  # Free length provides preload at either notch.

    def test_actual_fixed_slits_select_registered_pixels_and_mix_adjacent_frames(self):
        p, art = self.p,self.art
        left,top,right,bottom = art.proof_box
        mask = np.array(art.openings)
        self.assertEqual(len(self.parts["face"].holes),10)
        self.assertGreater(mask.mean(),.14)
        xx = np.arange(left,right)
        for pull in [0,30,60,90,120,150,180,188,120,0]:
            _,shift = self.link.solve(pull)
            pix = round(shift/p.pixel_mm)
            physical = np.array(art.proof(shift))
            np.testing.assert_array_equal(physical[~mask],np.array(art.face.crop(art.proof_box))[~mask])
            indices = (-p.strip_indices()[xx-pix])%4
            expected = np.zeros_like(physical)
            for i,frame in enumerate(self.frames):
                keep = indices == i
                source = np.asarray(frame)[top:bottom,xx-pix+i*p.strip_px]
                expected[:,keep] = source[:,keep]
            np.testing.assert_array_equal(physical[mask],expected[mask])
            n = min(pull,180)/60
            self.assertEqual(set(indices[mask.any(axis=0)]),{math.floor(n),math.ceil(n)})

    def test_pdf_and_svg_pack_match_the_optical_print_and_punched_parts(self):
        pdf = self.out/"long-pull/print-kit.pdf"
        self.assertEqual(pdf.read_bytes(),(self.out/"print-kit.pdf").read_bytes())
        with pymupdf.open(pdf) as doc:
            self.assertEqual(len(doc),6)
            for page in doc:
                self.assertNotIn(chr(0),page.get_text())
            ink = doc[4].get_images()
            self.assertEqual(len(ink),1)
            xref = ink[0][0]
            with Image.open(io.BytesIO(doc.extract_image(xref)["image"])) as extracted:
                np.testing.assert_array_equal(extracted,self.art.ink)
            bbox, = doc[4].get_image_rects(xref)
            ix,iy,iw,ih = self.art.ink_rect
            np.testing.assert_allclose(np.array([bbox.x0,bbox.y0,bbox.width,bbox.height])*25.4/72,
                                       [ix-56,iy+10,iw,ih],atol=.002)
            last = doc[5]
            for index,info in enumerate(sorted(last.get_image_info(xrefs=True),key=lambda im:im["bbox"][0])):
                with Image.open(io.BytesIO(doc.extract_image(info["xref"])["image"])) as proof:
                    np.testing.assert_array_equal(proof,self.art.proof(self.link.solve(index*60)[1]))
            self.assertEqual(len(last.get_images()),4)
        with ZipFile(self.out/"print-pack.zip") as kit:
            self.assertEqual(len(kit.namelist()),1+len(self.parts))
            for name,part in self.parts.items():
                svg = ElementTree.fromstring(kit.read(f"camera-lever-{name}.svg"))
                paths = svg.findall(".//{*}polygon")
                self.assertEqual(len(paths),1+len(part.holes))
                self.assertEqual(paths[-1].tag,"{http://www.w3.org/2000/svg}polygon")
                origin = np.min(part.outline,axis=0)
                for node,loop in zip(paths,[*part.holes,part.outline],strict=True):
                    coordinates = [list(map(float,p.split(","))) for p in node.attrib["points"].split()]
                    np.testing.assert_allclose(coordinates,np.array(loop)-origin,atol=.000051)
