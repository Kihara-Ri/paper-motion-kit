import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from zipfile import ZipFile

import numpy as np
from PIL import Image
import pymupdf

from papermotion.cli import build
from papermotion.core import Profile, normalize_frames
from papermotion.radial import RadialReveal, encode_radial
from papermotion.stock_art import FLOWERS, butterfly, eye, heart
from papermotion.stock_export import proof_region


PROJECT = Path(__file__).resolve().parents[1] / "examples/camera-shutter/short-stroke-collection.json"
NAMES = ["shutter", "blink", "butterfly", "heart", "glint", "water", "bloom"]


class SheetChecks:
    project = PROJECT
    names = NAMES

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        cls.manifest = build(cls.project, cls.out)
        cls.p = Profile.from_dict(cls.manifest["profile"])
        cls.model = cls.manifest["geometry"]

    def test_every_print_matches_the_single_pdf_book_and_archive_at_natural_size(self):
        names = [f"stock-{name}.png" for name in self.names]
        self.assertEqual(self.manifest["production_parts"], ["insert"])
        self.assertEqual([c["key"] for c in self.model["items"]], self.names)
        self.assertEqual(self.model["slotCount"], 38)
        hashes = set()
        with pymupdf.open(self.out/"print-kit.pdf") as book, ZipFile(self.out/"print-pack.zip") as archive:
            self.assertEqual(len(book), len(names))
            self.assertEqual(archive.namelist(), names)
            for i, name in enumerate(names):
                contents = (self.out/name).read_bytes()
                self.assertEqual(archive.read(name), contents)
                hashes.add(hashlib.sha256(contents).hexdigest())
                with Image.open(io.BytesIO(contents)) as im, pymupdf.open(self.out/Path(name).with_suffix(".pdf")) as one:
                    self.assertEqual(len(one), 1)
                    self.assertEqual(im.size, self.p.canvas_px)
                    self.assertAlmostEqual(im.info["dpi"][0], self.p.effective_dpi, delta=.015)
                    for doc, page in [(book, book[i]), (one, one[0])]:
                        self.assertAlmostEqual(page.rect.width*25.4/72, 210, places=4)
                        self.assertAlmostEqual(page.rect.height*25.4/72, 297, places=4)
                        self.assertIn(self.model["items"][i]["title"], page.get_text())
                        drawings = page.get_image_info(xrefs=True)
                        self.assertEqual(len(drawings), 4)
                        master = drawings[0]
                        box = pymupdf.Rect(master["bbox"])* (25.4/72)
                        self.assertAlmostEqual(box.x0, 15.5, places=4)
                        self.assertAlmostEqual(box.y0, 52, places=4)
                        self.assertAlmostEqual(box.width, im.width*self.p.pixel_mm, places=4)
                        self.assertAlmostEqual(box.height, im.height*self.p.pixel_mm, places=4)
                        raster = pymupdf.Pixmap(doc, master["xref"])
                        self.assertEqual(raster.samples, im.tobytes())
                    self.assertEqual(book[i].get_pixmap().samples, one[0].get_pixmap().samples)
        self.assertEqual(len(hashes), len(names))

class StockCollection(SheetChecks, unittest.TestCase):
    def test_two_phase_art_selects_the_actual_expected_ink_in_each_physical_slot(self):
        p = self.p
        x = (np.arange(p.canvas_px[0]) + .5)*p.pixel_mm
        for key, draw, states in [("blink", eye, [True,False]), ("butterfly", butterfly, [False,True]),
                                   ("heart", heart, [False,True])]:
            with Image.open(self.out/f"stock-{key}.png") as im:
                ink = np.asarray(im)
                frames = [np.asarray(draw(p, state)) for state in states]
                for steps, target in [(0,0), (1,1), (2,0), (1,1), (0,0)]:
                    world = x + steps*p.slit_width_mm
                    wx, _, ww, _ = p.window_mm
                    clear = ((world >= wx) & (world < wx+ww) &
                             ((world-p.grid_origin_mm) % p.period_mm < p.slit_width_mm))
                    np.testing.assert_array_equal(ink[:,clear], frames[target][:,clear])
        config = json.loads((PROJECT.parent/"wide-slit-radial.json").read_text())["animation"]
        inputs = normalize_frames([PROJECT.parent/name for name in config["files"]], p)
        lens = RadialReveal.from_spec(p,config)
        with Image.open(self.out/"stock-shutter.png") as shutter:
            self.assertEqual(shutter.tobytes(), encode_radial(inputs,p,lens).tobytes())

    def test_optical_beat_is_in_the_print_and_each_flower_starts_hidden(self):
        p = self.p
        # Compare the mean light entering each of the same fixed slits at three
        # pulls. Half a carrier period exchanges dark and bright bands.
        # Use slits that stay on the glass across all three pulls. At its rim
        # the print genuinely changes as an opaque part of the barrel slides in.
        for key, slits, y in [("glint",range(18,25),57), ("water",range(14,29),61)]:
            item = next(item for item in self.model["items"] if item["key"] == key)
            with Image.open(self.out/f"stock-{key}.png") as im:
                row = np.asarray(im)[round(y/p.pixel_mm),:,1]
                levels = []
                for distance in (0, item["cycle"]/2, item["cycle"]):
                    clear = [p.grid_origin_mm+i*p.period_mm+np.arange(.08,p.slit_width_mm,.08) for i in slits]
                    levels.append([row[((x-distance)/p.pixel_mm).astype(int)].mean() for x in clear])
                self.assertGreater(np.ptp(levels[0]), 29)
                self.assertLess(np.corrcoef(levels[:2])[0,1], -.72)
                self.assertGreater(np.corrcoef(levels[::2])[0,1], .92)
        stages = self.model["items"][-1]["stages"]
        self.assertEqual(stages, [(9,31), (72,98), (142,173)])
        with Image.open(self.out/"stock-bloom.png") as im:
            rgb = np.asarray(im).astype(int)
            # Unique pigment of the three purple flower heads.
            violet = (rgb[:,:,2] > rgb[:,:,0]+16) & (rgb[:,:,2] > rgb[:,:,1]+16)
            y,x = np.where(violet)
            x,y = (x+.5)*p.pixel_mm, (y+.5)*p.pixel_mm
            self.assertLess(y.max(), p.window_mm[1])
            accounted = np.zeros(len(x), bool)
            for panel, (start,end) in zip(FLOWERS, stages):
                bx, by, bw, bh = panel["box_mm"]
                inside = (x>=bx)&(x<bx+bw)&(y>=by)&(y<by+bh)
                self.assertGreater(inside.sum(), 800)
                self.assertFalse(np.any(x[inside]+start >= p.sleeve.width_mm))
                self.assertTrue(np.all(x[inside]+end >= p.sleeve.width_mm))
                accounted |= inside
            self.assertTrue(accounted.all())

    def test_public_and_embedded_sampler_use_one_unchanging_layer_per_card(self):
        sampler = (self.out/"stock-card-layers.html").read_text()
        self.assertLess(len(sampler.encode()), 1_000_000)
        alias = self.out/self.manifest["preview_alias"]
        for compact, html in [(True, sampler), (False, (alias/"index.html").read_text())]:
            self.assertEqual(html.count("<image "), 1)
            data = json.loads(html.split('id="sc-stock">')[1].split("</script>")[0])
            self.assertEqual(len(data["items"]), 7)
            for item in data["items"]:
                ink = self.out/f'stock-{item["key"]}.png'
                if compact:
                    with Image.open(io.BytesIO(base64.b64decode(item["src"].split(",")[1]))) as im, Image.open(ink) as full:
                        self.assertEqual(im.tobytes(), full.reduce(3).tobytes())
                        self.assertAlmostEqual(item["imageMm"][0], im.width*3*self.p.pixel_mm)
                else:
                    self.assertEqual(item["src"], ink.name)
                    self.assertTrue((alias/ink.with_suffix(".pdf").name).is_file())


class ScanimationCollection(SheetChecks, unittest.TestCase):
    project = PROJECT.with_name("stock-collection.json")
    names = ["fish", "bicycle", "shutter"]

    def setUp(self):
        px = self.p.pixel_mm
        self.x = (np.arange(self.p.canvas_px[0])[None, :] + .5)*px
        self.y = (np.arange(self.p.canvas_px[1])[:, None] + .5)*px

    def seen(self, pull):
        x = self.x + pull
        left, top, width, height = self.p.window_mm
        return ((x >= left) & (x < left+width) & (self.y >= top) & (self.y < top+height) &
                ((x-self.p.grid_origin_mm) % self.p.period_mm < self.p.slit_width_mm))

    def harmonic(self, ink, region, angle, pulls):
        # Read only paper samples physically exposed in the slits, and estimate
        # the position of the dark shape by its circular first moment.
        basis = np.exp(1j*np.broadcast_to(angle, ink.shape))
        signal = []
        for distance in pulls:
            visible = region & self.seen(distance)
            darkness = ink[visible]
            signal.append(np.mean((darkness-darkness.mean())*basis[visible]))
        return np.array(signal)

    def test_wheels_keep_turning_forward_across_multiple_registers_and_reverse(self):
        with Image.open(self.out/"stock-bicycle.png") as im:
            dark = np.all(np.asarray(im) == [24,54,55], axis=2)
        for cx, register in [(37,0), (120,0), (120,4), (37,24)]:
            dx, dy = self.x-cx, self.y-61
            radius = np.hypot(dx,dy)
            phase = 3*np.arctan2(dy,dx) - .75*radius/21.5
            ds = self.p.period_mm*(register + np.arange(9)/8)
            measured = self.harmonic(dark, (radius>10)&(radius<18.6), phase, np.r_[ds,ds[-2::-1]])
            self.assertGreater(abs(measured).min(), .15)
            angles = np.unwrap(np.angle(measured))/3
            advance = np.diff(angles[:9])
            self.assertTrue(np.all((advance > .19) & (advance < .33)))
            self.assertAlmostEqual(angles[8]-angles[0], 2*np.pi/3, delta=.035)
            np.testing.assert_allclose(angles[8:], angles[8::-1], atol=1e-8)

    def test_beads_travel_into_the_mouth_and_tail_still_beats_late_in_the_pull(self):
        with Image.open(self.out/"stock-fish.png") as im:
            image = np.array(im)
        blue = np.all(image==[17,57,129], axis=2)
        school = (self.x>=78) & (self.x<=154) & (np.abs(self.y-51)<6)
        for register in (0,5,8):
            ds = self.p.period_mm*(register+np.arange(9)/8)
            measured = self.harmonic(blue, school, (self.x-70)*2*np.pi/32, ds)
            self.assertGreater(abs(measured).min(), .045)
            advances = np.diff(np.unwrap(np.angle(measured)))
            self.assertTrue(np.all((advances < -.22) & (advances > -1.7)))
            self.assertAlmostEqual(advances.sum(), -2*np.pi, delta=.12)
        tail = np.all(image==[25,63,89],axis=2) & (self.x>4) & (self.x<13)
        def tail_height(phase):
            row, _ = np.where(tail & self.seen((36+phase)*self.p.period_mm))
            return (row.mean()+.5)*self.p.pixel_mm
        self.assertGreater(tail_height(.25)-tail_height(.75),5)

    def test_glass_and_empty_sleeve_are_physical_in_print_and_preview(self):
        p = self.p
        cfg = json.loads((self.project.parent/"wide-slit-radial.json").read_text())["animation"]
        frames = normalize_frames([self.project.parent/name for name in cfg["files"]], p)
        registration = RadialReveal.from_spec(p, cfg)
        with Image.open(self.out/"stock-shutter.png") as shutter:
            self.assertEqual(shutter.tobytes(), encode_radial(frames,p,registration).tobytes())
        self.assertEqual(self.manifest["mechanism"], "existing-sleeve-scanimation")
        self.assertEqual(self.manifest["stroke_mm"], 180)
        for key in self.names:
            with Image.open(self.out/f"stock-{key}.png") as im:
                region = (12, 16, 156, 73)
                decoded = proof_region(SimpleNamespace(ink=im),p,180,region)
                self.assertEqual(set(color for _,color in decoded.getcolors()),
                                 {(233,3,4),(255,250,240)})
        for name in ["print-studio/index.html", "stock-card-layers.html"]:
            html = (self.out/name).read_text()
            self.assertEqual(html.count("<image "), 1)
            data = json.loads(html.split('id="sc-stock">')[1].split("</script>")[0])
            self.assertEqual(data["layout"], "scanimation")
            self.assertEqual(data["travelMm"], 180)
            for entry in data["items"]:
                path = self.out/f'stock-{entry["key"]}.png'
                if name == "stock-card-layers.html":
                    with Image.open(io.BytesIO(base64.b64decode(entry["src"].split(",")[1]))) as thumb:
                        with Image.open(path) as full:
                            self.assertEqual(thumb.tobytes(), full.reduce(3).tobytes())
                else:
                    self.assertEqual(entry["src"],path.name)


class FullDrawCollection(SheetChecks, unittest.TestCase):
    project = PROJECT.with_name("full-draw-collection.json")

    def test_whole_travel_is_the_default_in_both_entry_points_and_every_design(self):
        self.assertEqual(self.manifest["mechanism"], "existing-sleeve-continuous-edge-reveal")
        self.assertEqual(self.manifest["stroke_mm"], 180)
        self.assertEqual(self.model["paperAtMouthMm"], 1)
        self.assertTrue(all(c["mode"]=="panorama" and c["cycle"]==0 for c in self.model["items"]))
        for name in ["preview.html", self.manifest["preview_alias"]+"/index.html", "stock-card-layers.html"]:
            content = (self.out/name).read_text()
            self.assertIn('data-view="full" aria-pressed="true"',content)
            self.assertRegex(content,r'id="sc-distance" type="range" min="0" max="180(?:\.0)?"')
            data = json.loads(content.split('id="sc-stock">')[1].split("</script>")[0])
            self.assertEqual(data["layout"], "full-draw")
            if name == "stock-card-layers.html":
                self.assertLess(len(content.encode()), 1_000_000)
                for item in data["items"]:
                    with Image.open(io.BytesIO(base64.b64decode(item["src"].split(",")[1]))) as thumb:
                        with Image.open(self.out/f'stock-{item["key"]}.png') as full:
                            self.assertEqual(thumb.tobytes(), full.reduce(3).tobytes())

    def test_camera_opens_at_the_mouth_across_the_entire_physical_sheet(self):
        px = self.p.pixel_mm
        with Image.open(self.out/"stock-shutter.png") as im:
            pixels = np.asarray(im).astype(int)
        gold = np.all(pixels == (211,160,83), axis=2)
        def opening(distance):
            column = int((180-distance+.01)/px)
            upper,lower = np.flatnonzero(gold[:,column])[[0,-1]]
            return (lower-upper)*px
        gaps = np.array([opening(distance) for distance in np.arange(1.1,180,.5)])
        self.assertTrue(np.all(np.diff(gaps) >= 0))
        self.assertLess(gaps[0], 1.8)
        self.assertGreater(gaps[-1], 89)
        self.assertGreater(gaps[len(gaps)//2], 42)
        # Returning to the same grille phase must continue the reveal.
        for distance in (2, 26, 77, 101, 130, 173):
            self.assertGreater(opening(distance+4.04)-opening(distance), 6*px)
        purple = (pixels[:,:,2] > pixels[:,:,1]+14) & (pixels[:,:,2] > pixels[:,:,0]+5)
        ys,xs = np.where(purple)
        self.assertGreater(len(xs), 2000)
        self.assertLess((ys.max()+1)*px,self.p.window_mm[1])
        self.assertLess((xs.max()+1)*px,30)
        x = (xs+.5)*px
        # Petals above the slots appear only by crossing the mouth.
        exposed = lambda d: np.count_nonzero(x+d>=self.p.sleeve.width_mm)
        self.assertEqual(exposed(150),0)
        self.assertTrue(0<exposed(158)<len(x))
        self.assertEqual(exposed(170),len(x))

    def test_glint_and_water_travel_in_one_direction_and_eye_blinks_once(self):
        p = self.p
        distances = np.linspace(2,180,75)
        columns = ((p.sleeve.width_mm-distances+.01)/p.pixel_mm).astype(int)
        def sample(name):
            with Image.open(self.out/f"stock-{name}.png") as im:
                return np.asarray(im)[:,columns,:].astype(int)
        shine = sample("glint")[:,:,1].argmax(axis=0)*p.pixel_mm
        self.assertTrue(np.all(np.diff(shine)>=0))
        self.assertGreater(shine[-1]-shine[0],72)
        waterline = np.all(sample("water")==[247,224,166],axis=2)
        rows = np.array([np.where(col)[0].mean() for col in waterline.T])*p.pixel_mm
        self.assertTrue(np.all(np.diff(rows)<=0))
        self.assertGreater(rows[0]-rows[-1],57)
        eyes = np.all(sample("blink")==[38,44,48],axis=2)
        aperture = np.array([np.ptp(np.where(col)[0]) for col in eyes.T])*p.pixel_mm
        middle = aperture.argmin()
        self.assertTrue(34<middle<40)
        self.assertGreater(aperture[0],45)
        self.assertLess(aperture[middle],2.5)
        self.assertGreater(aperture[-1],45)
