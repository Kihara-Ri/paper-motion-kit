import unittest
import tempfile
import sys
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

from papermotion.optics import ASSETS, CARDS, settings, expression, encode, coordinates
from papermotion.workshop import respond
from papermotion.cli import build

BASE = Path(__file__).resolve().parents[1]


class WorkshopTests(unittest.TestCase):
    def test_built_in_cards(self):
        self.assertEqual([c["no"] for c in CARDS], [f"{i:02}" for i in range(1, 29)])
        self.assertEqual([c["no"] for c in CARDS if c["tilt"]], ["07", "09"])
        for card in CARDS:
            self.assertTrue((ASSETS/f"cards/{card['no']}.webp").is_file())
            for i in range(3):
                with Image.open(ASSETS/f"cards/{card['no']}-{i}.png") as im:
                    self.assertEqual(im.size, (145*14, 105*14))

    def test_single_print_file(self):
        job = dict(settings=dict(mode="fixed"), frames=[f"cards/13-{i}.png" for i in range(3)])
        for paper, size in (("A4", [210, 297]), ("2L", [178, 127])):
            with pymupdf.open(stream=respond({**job, "paper": paper}, True), filetype="pdf") as doc:
                np.testing.assert_allclose(sorted(np.array(doc[0].rect)[2:]*25.4/72), sorted(size), atol=.01)
        with self.assertRaises(ValueError):
            respond({**job, "paper": "A3"}, True)
        with self.assertRaises(ValueError):
            respond(dict(settings=dict(mode="slide", width=170), frames=job["frames"], paper="2L"), True)
        with self.assertRaises(Exception):
            respond({**job, "frames": ["../optics.py"]*3}, True)

    def test_preset_is_locked(self):
        s = settings(dict(mode="fixed", count=8, pitch=2, opening=1, angle=90))
        self.assertEqual((s["count"], s["pitch"], s["opening"], s["angle"]), (3, 1.768, .37, 0))
        self.assertAlmostEqual((s["pitch"]/3-s["opening"])/2, .109666667)

    def test_formula(self):
        for arg in ("x.real", "1/0", "sqrt(-x)", "open('x')", "pi+123", "[x]"):
            with self.assertRaises(ValueError):
                expression(arg)
        self.assertAlmostEqual(expression("2*sin(2*pi*x)")[2048], 2)
        with self.assertRaises(ValueError):
            settings(dict(mode="slide", opening=1.1))
        with self.assertRaises(ValueError):
            settings(dict(mode="nested", secondOpening=4))

    def test_slide_and_nested_visible_pixels(self):
        for mode in ("slide", "nested"):
            s = settings(dict(mode=mode, width=50, height=50, pitch=3,
                              formula="sin(4*pi*x)",secondPitch=4))
            groups=2 if mode=="nested" else 1
            ims=[Image.new("RGB",(10,10),(i*30,0,0)) for i in range(3*groups)]
            layers=encode(s,ims,True)
            ink=np.asarray(layers["interlaced"])[:,:,0]
            for group in range(groups):
                for i in range(3):
                    visible=np.roll(np.asarray(layers["mask1"])[:,:,1]==0,9*i,axis=1)
                    if groups==2:
                        visible &= np.roll(np.asarray(layers["mask2"])[:,:,1]==0,18*group,axis=0)
                    visible[:20]=False
                    visible[:,:20]=False
                    self.assertGreater(visible.sum(),1000)
                    self.assertTrue(np.all(ink[visible]==30*(3*group+i)))

    def test_rotation_and_diagonal(self):
        curve=expression("2*x")
        theta=np.linspace(0,2*np.pi,100)
        x,y=30*np.cos(theta),30*np.sin(theta)
        for mode in ("rotate","slide"):
            s=settings(dict(mode=mode,angle=47))
            u=coordinates(s,x,y,curve)
            if mode=="rotate":
                delta=2*np.pi/s["cycles"]/3
                xx,yy=30*np.cos(theta+delta),30*np.sin(theta+delta)
            else:
                xx,yy=x+np.cos(np.radians(47)),y+np.sin(np.radians(47))
            v=coordinates(s,xx,yy,curve)
            np.testing.assert_allclose((v-u)%1,1/3,atol=1e-8)

    def test_view_registration(self):
        s=settings(dict(mode="view",width=50,height=50,pitch=3,gap=20,distance=200))
        layers=encode(s,[Image.new("RGB",(10,10),(50*i,0,0)) for i in range(3)],True)
        ink=np.asarray(layers["interlaced"])[225,:,0]
        for k in range(-6,7):
            for i in range(3):
                # Projection of the central ray through each slit onto the rear plane.
                eye=-i*(s["distance"]+s["gap"])/s["gap"]
                index=int(225+(3*k*1.1-eye*s["gap"]/s["distance"])*9)
                self.assertEqual(ink[index],i*50)

    def test_mixed_independent_control(self):
        from docs.check_mixed import decode
        from papermotion.optics import MIXES
        ims=[Image.new("RGB",(10,10),(i*30,0,0)) for i in range(6)]
        for mode in MIXES:
            with self.subTest(mode=mode):
                s=settings(dict(mode=mode,width=50,height=50,angle=15,secondAngle=75,
                                gap=12,distance=360,cycles=9,formula=".25*x",
                                secondFormula=".5*x",opening=.55,secondOpening=1.8))
                layers=encode(s,ims,True)
                pixels=np.asarray(layers["interlaced"])[:,:,0]
                for g in range(2):
                    for i in range(3):
                        visible=decode(s,layers,g,i)
                        self.assertGreater(visible.sum(),1000)
                        self.assertTrue(np.all(pixels[visible]==30*(3*g+i)))

    def test_fixed_pdf_registration(self):
        sys.path.insert(0,str(BASE/"output/grid-145/physical"))
        try:
            import check
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as target:
            job=BASE/"examples/studio/grid-145.json"
            out=Path(target)
            manifest=build(job,out)
            self.assertIn("studio-A4",manifest["outputs"])
            with pymupdf.open(out/"studio-A4.pdf") as doc:
                for dpi in [300,600]:
                    for errors,_ in check.check_page(doc[0],[3,3],dpi,False):
                        self.assertEqual(errors,[0.,0.,0.])
            with pymupdf.open(out/"studio-2L.pdf") as doc:
                np.testing.assert_allclose(np.array(doc[0].rect)[2:]*25.4/72,[178,127],atol=.001)
