import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from PIL import Image

from papermotion.core import Profile, interlace, prepare_front
from papermotion.export import export_print_kit

try:
    import fitz
except ImportError:
    fitz = None


class ExportGeometryTests(unittest.TestCase):
    def setUp(self):
        self.profile = Profile(
            name="fractional-boundary-test",
            insert_width_mm=23.93,
            insert_height_mm=20.07,
            window_mm=(7.2, 5, 12, 10),
            frame_count=4,
            slit_width_mm=0.4,
            target_dpi=600,
            max_pull_mm=3.2,
        )
        self.frames = [Image.new("RGB", self.profile.canvas_px, (40 * i, 60, 80)) for i in range(4)]
        self.mixed = interlace(self.frames, self.profile)
        self.front = prepare_front(Image.new("RGB", self.profile.canvas_px, "white"), self.profile)

    def test_svg_dimensions_and_global_barrier_phase(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = export_print_kit(folder, self.profile, self.mixed, self.front)
            root = ET.parse(paths["insert_trim_svg"]).getroot()
            self.assertEqual(root.attrib["width"], "23.93mm")
            self.assertEqual(root.attrib["height"], "20.07mm")
            barrier = ET.parse(paths["barrier_svg"]).getroot()
            group = next(node for node in barrier.iter() if node.attrib.get("clip-path") == "url(#window)")
            stripes = list(group)
            self.assertAlmostEqual(float(stripes[0].attrib["x"]), self.profile.slit_width_mm)
            self.assertAlmostEqual(float(stripes[1].attrib["x"]) - float(stripes[0].attrib["x"]), self.profile.period_mm)
            self.assertAlmostEqual(float(stripes[0].attrib["width"]), 1.2)

    def test_front_cut_contract_rejects_opaque_aperture(self):
        bad_front = Image.new("RGBA", self.profile.canvas_px, (255, 255, 255, 255))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "aperture"):
                export_print_kit(folder, self.profile, self.mixed, bad_front)

    @unittest.skipIf(fitz is None, "Install the optional test dependency PyMuPDF")
    def test_pdf_uses_natural_bitmap_size_and_real_50mm_rulers(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = export_print_kit(folder, self.profile, self.mixed, self.front)
            with fitz.open(paths["pdf"]) as doc:
                self.assertEqual(len(doc), 4)
                factor = 72 / 25.4
                self.assertAlmostEqual(doc[0].rect.width, 210 * factor, places=3)
                self.assertAlmostEqual(doc[0].rect.height, 297 * factor, places=3)
                image = doc[0].get_images(full=True)[0]
                rect = doc[0].get_image_rects(image[0])[0]
                self.assertAlmostEqual(rect.width, self.mixed.width * self.profile.pixel_mm * factor, places=3)
                self.assertAlmostEqual(rect.height, self.mixed.height * self.profile.pixel_mm * factor, places=3)
                self.assertGreater(rect.width, self.profile.insert_width_mm * factor)
                directions = set()
                for drawing in doc[3].get_drawings():
                    for item in drawing["items"]:
                        if item[0] != "l":
                            continue
                        start, end = item[1:3]
                        dx, dy = end.x - start.x, end.y - start.y
                        if abs(math.hypot(dx, dy) - 50 * factor) < 0.0002:
                            directions.add("horizontal" if abs(dy) < 0.0002 else "vertical")
                self.assertEqual(directions, {"horizontal", "vertical"})

    def test_same_inputs_produce_same_pdf_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            a = export_print_kit(Path(folder) / "a", self.profile, self.mixed, self.front)
            b = export_print_kit(Path(folder) / "b", self.profile, self.mixed, self.front)
            self.assertEqual(a["pdf"].read_bytes(), b["pdf"].read_bytes())


if __name__ == "__main__":
    unittest.main()
