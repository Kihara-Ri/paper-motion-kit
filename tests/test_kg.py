import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'idea-cards'))


@unittest.skipUnless(Path('/System/Library/Fonts/Supplemental/Arial Unicode.ttf').exists(), 'card art uses a macOS font')
class KGTest(unittest.TestCase):
    def test_grid_matches_the_film(self):
        import kg
        ids, x = kg.frame_of_column(kg.P), kg.columns()
        self.assertEqual(kg.SIZE, (1795, 1205))
        for i in range(3):     # film moved right by i thirds of a period shows frame i
            seen = kg.slit(i*kg.P/3, kg.P, kg.OPEN)[0]
            self.assertEqual(set(ids[seen]), {i})
        starts = x[1:][(ids[1:] == 0) & (ids[:-1] != 0)]
        self.assertAlmostEqual(float(np.diff(starts).mean()), kg.P, places=3)

    def test_export_with_measured_scale(self):
        import kg
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            report = kg.build(out, 1.012, {'06', '07', '13'}, None, 1)     # assertions run inside
            self.assertAlmostEqual(report['file_pitch_mm'], 1.768/1.012, places=4)
            self.assertEqual([c['no'] for c in report['cards']], ['06', '07', '13'])
            with Image.open(out/'raster'/report['cards'][0]['raster']) as im:
                self.assertEqual((im.size, im.mode), ((1795, 1205), 'RGB'))
                self.assertEqual(im.info['icc_profile'], kg.srgb_profile())
            with self.assertRaises(ValueError):
                kg.build(out, 1.1, {'06'}, None, 1)


if __name__ == '__main__':
    unittest.main()
