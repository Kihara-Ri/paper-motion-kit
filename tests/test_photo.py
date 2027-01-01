import io
import unittest

import numpy as np
from PIL import Image

from papermotion import photo
from papermotion.optics import PRESET
from papermotion.workshop import respond

FIXED = dict(PRESET, mode="fixed")
FRAMES = [Image.new("RGBA", (1450, 1050), c) for c in ((255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255))]


class PhotoTest(unittest.TestCase):
    def test_every_size(self):
        for paper in photo.PAPERS:
            still = photo.sheet(FIXED, FRAMES, paper, "static", frame=1)
            self.assertEqual(still.size, photo.pixels(paper))
            self.assertEqual(still.getpixel((still.width//2, still.height//2)), (0, 255, 0))
            row = np.asarray(photo.sheet(FIXED, FRAMES, paper))[photo.pixels(paper)[1]//2]
            ids = photo.stripe_ids(len(row), FIXED["pitch"])
            inked = (row < 255).any(1)
            self.assertTrue((row[inked].argmax(1) == ids[inked]).all(), paper)

    def test_scale_and_calibration(self):
        for bad in (.9, 1.1):
            with self.assertRaises(ValueError):
                photo.sheet(FIXED, FRAMES, "KG", scale=bad)
        for which in "AB":
            self.assertEqual(photo.calibration("hagaki", which, 1.012).size, photo.pixels("hagaki"))
            self.assertEqual(photo.calibration("L", which).size, photo.pixels("L"))

    def test_lawson_measured_preset(self):
        scale = 0.9387124536811292
        img = photo.sheet(FIXED, FRAMES, "hagaki", scale=scale)
        self.assertEqual(img.size, (1748, 1181))
        expected = photo.stripe_ids(img.width, FIXED["pitch"]/scale)
        row = np.asarray(img)[img.height//2]
        self.assertTrue(np.array_equal(row.argmax(1), expected))
        self.assertAlmostEqual(FIXED["pitch"]/scale, 1.8834308558, places=9)
        self.assertFalse((row == 255).all(1).any())
        for which in "AB":
            self.assertEqual(photo.calibration("hagaki", which, scale).size, img.size)
        for bad in (.84, 1.09):
            with self.assertRaises(ValueError):
                photo.sheet(FIXED, FRAMES, "hagaki", scale=bad)
        job = dict(settings=dict(mode="fixed"), frames=[f"cards/13-{i}.png" for i in range(3)])
        with Image.open(io.BytesIO(respond(dict(job, sheet=dict(paper="hagaki", ruler=scale*100)), True))) as actual:
            self.assertEqual(actual.size, (1748, 1181))
            self.assertEqual(round(actual.info["dpi"][0]), 300)
            self.assertIn("icc_profile", actual.info)

    def test_download_is_a_print_file(self):
        job = dict(settings=dict(mode="fixed"), frames=[f"cards/13-{i}.png" for i in range(3)])
        with Image.open(io.BytesIO(respond(dict(job, sheet=dict(paper="KG")), True))) as im:
            self.assertEqual((im.format, im.size, round(im.info["dpi"][0])), ("JPEG", (1795, 1205), 300))
            self.assertIn("icc_profile", im.info)


if __name__ == "__main__":
    unittest.main()
