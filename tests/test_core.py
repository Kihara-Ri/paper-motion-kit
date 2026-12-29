"""Regression checks for physical alignment, translation, and frame coordinates."""

import unittest

import numpy as np
from PIL import Image, ImageDraw

from papermotion.core import Profile, barrier_mask, interlace, normalize_frames, prepare_front, simulate, union_alpha_bbox
from papermotion.demo import make_iris_frames


def profile(**changes):
    data = dict(name="small-test", insert_width_mm=24, insert_height_mm=16,
                window_mm=[4, 2, 16, 12], frame_count=4, slit_width_mm=0.4,
                target_dpi=254, pull_direction="right", max_pull_mm=3.2)
    data.update(changes)
    return Profile.from_dict(data)


class PhysicalProfileTests(unittest.TestCase):
    def test_mask_and_front_use_only_the_profile_rectangular_window(self):
        p = profile()
        x0, y0, x1, y1 = p.window_box_px
        inside = np.zeros((p.canvas_px[1], p.canvas_px[0]), dtype=bool)
        inside[y0:y1, x0:x1] = True
        mask = np.asarray(barrier_mask(p))
        self.assertTrue(np.all(mask[~inside] == 255))
        self.assertTrue(np.any(mask[inside] == 0))
        original = Image.new("RGBA", p.canvas_px, (0, 0, 0, 0))
        prepared = prepare_front(original, p)
        alpha = np.asarray(prepared.getchannel("A"))
        self.assertTrue(np.all(alpha[~inside] == 255))
        self.assertTrue(np.all(alpha[inside] == 0))
        self.assertEqual(prepared.getpixel((0, 0)), (255, 255, 255, 255))
        plain = Image.new("RGB", p.canvas_px, "white")
        rendered = np.asarray(simulate(plain, p, 0))
        self.assertTrue(np.all(rendered[~inside] == 0))

    def test_derived_sampling_keeps_physical_pitch(self):
        p = profile(target_dpi=600)
        self.assertEqual(p.strip_px, 10)
        self.assertAlmostEqual(p.effective_dpi, 635)
        self.assertAlmostEqual(p.strip_px * p.pixel_mm, 0.4)
        self.assertAlmostEqual(p.period_px * p.pixel_mm, 1.6)
        self.assertGreaterEqual(p.canvas_px[0] * p.pixel_mm, p.insert_width_mm)
        self.assertLess(p.canvas_px[0] * p.pixel_mm - p.insert_width_mm, p.pixel_mm)

    def test_profile_rejects_uncovered_window_during_pull(self):
        with self.assertRaisesRegex(ValueError, "paper remains"):
            profile(window_mm=[2, 2, 16, 12])
        with self.assertRaisesRegex(ValueError, "inside"):
            profile(window_mm=[10, 2, 16, 12])
        with self.assertRaisesRegex(ValueError, "only"):
            profile(pull_direction="left")


class AlignmentTests(unittest.TestCase):
    def test_pulling_right_selects_forward_frames_at_fixed_slits(self):
        p = profile()
        width, height = p.canvas_px
        frames = []
        for index in range(4):
            # Non-uniform x/y values catch accidental recentering and coordinate loss.
            values = np.zeros((height, width, 3), dtype=np.uint8)
            values[:, :, 0] = 30 + index * 50
            values[:, :, 1] = np.arange(width)[None, :] % 251
            values[:, :, 2] = np.arange(height)[:, None] % 251
            frames.append(Image.fromarray(values))
        encoded = interlace(frames, p)
        mask = np.asarray(barrier_mask(p))
        x0, y0, x1, y1 = p.window_box_px
        for phase in range(4):
            shifted = np.asarray(simulate(encoded, p, phase * p.slit_width_mm))
            source = np.asarray(frames[phase])
            offset = phase * p.strip_px
            for x in range(x0, x1):
                if mask[y0, x] == 0:
                    np.testing.assert_array_equal(shifted[y0:y1, x], source[y0:y1, x - offset])
                else:
                    self.assertTrue(np.all(shifted[y0:y1, x] == 0))

    def test_one_period_restores_phase_but_not_position(self):
        p = profile()
        frames = []
        for index in range(4):
            frame = Image.new("RGB", p.canvas_px, "white")
            ImageDraw.Draw(frame).rectangle((85, 45, 105, 110), fill=(30 + index * 40,) * 3)
            frames.append(frame)
        encoded = interlace(frames, p)
        initial = np.asarray(simulate(encoded, p, 0))
        later = np.asarray(simulate(encoded, p, p.period_mm))
        self.assertFalse(np.array_equal(initial, later))
        x0, y0, x1, y1 = p.window_box_px
        np.testing.assert_array_equal(later[y0:y1, x0 + p.period_px:x1], initial[y0:y1, x0:x1 - p.period_px])

    def test_fractional_pull_keeps_black_bar_positions_fixed(self):
        p = profile()
        frames = [Image.new("RGB", p.canvas_px, (120 + i * 20,) * 3) for i in range(4)]
        encoded = interlace(frames, p)
        x0, y0, x1, y1 = p.window_box_px
        mask = np.asarray(barrier_mask(p))[y0:y1, x0:x1] == 255
        for pull in (0, 0.13, 0.4, 1.17, 3.2):
            pixels = np.asarray(simulate(encoded, p, pull))[y0:y1, x0:x1]
            self.assertTrue(np.all(pixels[mask] == 0))
        with self.assertRaisesRegex(ValueError, "exceeds"):
            simulate(encoded, p, 4)


class NormalizationTests(unittest.TestCase):
    def test_common_transform_preserves_frame_relative_positions(self):
        p = profile()
        a = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
        b = a.copy()
        ImageDraw.Draw(a).rectangle((4, 10, 9, 20), fill="black")
        ImageDraw.Draw(b).rectangle((24, 10, 29, 20), fill="black")
        normalized = normalize_frames([a, b, a, b], p, [4, 2, 12, 12])
        centers = []
        for frame in normalized[:2]:
            ys, xs = np.where(np.asarray(frame)[:, :, 0] < 128)
            centers.append((xs.mean(), ys.mean()))
        self.assertAlmostEqual(centers[1][0] - centers[0][0], 60, delta=0.1)
        self.assertAlmostEqual(centers[0][1], centers[1][1], delta=0.1)
        self.assertEqual(union_alpha_bbox([a, b]), (4, 10, 30, 21))
        self.assertEqual(normalized[0].getpixel((0, 0)), (255, 255, 255))

    def test_different_source_sizes_are_rejected(self):
        p = profile()
        with self.assertRaisesRegex(ValueError, "same source canvas"):
            normalize_frames([Image.new("RGB", (30, 30)), Image.new("RGB", (31, 30))] * 2, p)


class SubjectAnimationTests(unittest.TestCase):
    def test_static_rgba_subject_keeps_geometry_and_alpha_across_openings(self):
        p = profile(max_pull_mm=1.6)
        subject = Image.new("RGBA", (80, 40), (0, 0, 0, 0))
        draw = ImageDraw.Draw(subject)
        draw.rectangle((2, 2, 77, 37), fill=(230, 30, 55, 255))
        draw.rectangle((34, 14, 45, 25), fill=(0, 0, 0, 0))
        frames = make_iris_frames(p, subject=subject)
        half = np.asarray(frames[1])
        full = np.asarray(frames[2])
        # The color region uniquely identifies the subject; all other artwork
        # is gray. Already visible pixels must stay at their original positions.
        half_subject = half.max(axis=2).astype(int) - half.min(axis=2).astype(int) > 40
        full_subject = full.max(axis=2).astype(int) - full.min(axis=2).astype(int) > 40
        self.assertGreater(int(half_subject.sum()), 20)
        self.assertGreater(int(full_subject.sum()), int(half_subject.sum()))
        np.testing.assert_array_equal(half[half_subject], full[half_subject])
        ys, xs = np.where(full_subject)
        self.assertAlmostEqual((xs.max() - xs.min() + 1) / (ys.max() - ys.min() + 1), 76 / 36, delta=0.2)
        x0, y0, x1, y1 = p.window_box_px
        cx, cy = round((x0 + x1) / 2), round((y0 + y1) / 2)
        self.assertLessEqual(abs((xs.min() + xs.max()) / 2 - cx), 1)
        self.assertLessEqual(abs((ys.min() + ys.max()) / 2 - cy), 1)
        self.assertEqual(frames[2].getpixel((cx, cy)), (12, 12, 12))


if __name__ == "__main__":
    unittest.main()
