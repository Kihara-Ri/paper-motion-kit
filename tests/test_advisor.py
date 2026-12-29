import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from papermotion.advisor import apertures, candidates, compare
from papermotion.optics import settings, artwork, MIXES, motions


class AdvisorTests(unittest.TestCase):
    def test_fixed_options_never_change_optics(self):
        s=settings({"mode":"fixed"})
        opts=list(candidates(s))
        self.assertEqual(5,len(opts))
        for _,proposal in opts:
            new=settings({**s,**proposal})
            self.assertEqual({**s,**proposal},new)
            self.assertEqual(set(proposal)-{"artShift"},set())
        im=Image.new("RGB",(1450,1050),"black")
        shifted=artwork(im,im.size,settings({"mode":"fixed","artShift":.589}))
        self.assertEqual(shifted.getpixel((0,525)),(255,255,255))
        self.assertEqual(shifted.getpixel((1449,525)),(0,0,0))
        with self.assertRaises(ValueError):
            settings({"mode":"fixed","artShift":2})

    def test_apertures_keep_frame_order(self):
        s=settings({})
        for i,(alpha,_) in enumerate(apertures(s,(1450,1050))):
            x=round((72.5+i*1.768/3)*10)
            self.assertGreater(alpha[300,x],.95)
            self.assertEqual(alpha[300,x+4],0)
            self.assertAlmostEqual(float(alpha.mean()),.370/1.768,delta=.002)

    def test_modes(self):
        for mode in (*MIXES,"nested","view","slide","rotate"):
            s=settings({"mode":mode,"width":60,"height":60})
            for _,proposal in candidates(s):
                option=settings({**s,**proposal})
                stops=list(apertures(option,(192,192)))
                self.assertEqual(len(stops),3*len(motions(mode)))
                for alpha,_ in stops:
                    self.assertGreater(alpha.sum(),10)
                    self.assertTrue(np.all((0<=alpha)&(alpha<=1)))

    @patch("papermotion.advisor.engine",return_value=None)
    def test_repeats_and_fallback(self,_model):
        s=settings({"mode":"nested","width":42,"height":40})
        images=[Image.new("RGB",(80,80),color) for color in ("red","red","white","white","blue","black")]
        report=compare(s,images)
        self.assertFalse(report["full"])
        self.assertEqual(report["repeated"],[False,True,False,False,False,False])
        self.assertIsNone(report["options"][0]["ssim"])
        self.assertEqual(len(report["options"][0]["frames"]),6)
        if report["best"]:
            self.assertGreaterEqual(report["gain"],.02)

    def test_shift_in_print_and_replay(self):
        import json
        import tempfile
        from pathlib import Path
        import pymupdf as fitz
        from papermotion.workshop import bundle, compile_project
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            s=settings({"mode":"fixed","artShift":.589})
            images=[Image.new("RGB",(145,105),"black") for _ in range(3)]
            bundle(out,s,images)
            job=json.loads((out/"studio.json").read_text())
            self.assertEqual(job["settings"]["artShift"],.589)
            with fitz.open(out/"studio-2L.pdf") as doc:
                pix=doc[0].get_pixmap(matrix=fitz.Matrix(5,5))
                def value(x):
                    return pix.pixel(round((16.5+x)*5*72/25.4),round(60*5*72/25.4))[0]
                self.assertGreater(value(.5),240)
                self.assertLess(value(3.5),10)
            replay=out/"replay"
            replay.mkdir()
            compile_project(job,out,replay)
            self.assertEqual((out/"interlaced.png").read_bytes(),(replay/"interlaced.png").read_bytes())
