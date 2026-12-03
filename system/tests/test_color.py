"""The palette is tested as numbers: contrast, grayscale separation and color-vision separation."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import theme as T

TEXT_MIN = 4.5  # WCAG 2.2 AA, normal text
MARK_MIN = 3.0  # WCAG 2.2 AA, graphical objects
GRAY_MIN = 15.0  # CIE L* units between two colors that carry different meanings
CVD_MIN = 20.0  # CIE76 units under each color-vision simulation


class ColorTests(unittest.TestCase):
    def test_reference_values(self):
        self.assertAlmostEqual(T.contrast("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(T.lightness("#ffffff"), 100.0, places=1)
        self.assertAlmostEqual(T.lightness("#777777"), 50.0, delta=0.5)
        self.assertLess(T.difference("#ff0000", "#00a000", "deuteranopia"), T.difference("#ff0000", "#00a000"))

    def test_text_contrast(self):
        for name in ("INK", "MUTED", "INCREASE", "DECREASE"):
            for ground in (T.PAPER, T.TILE, "#ffffff"):
                self.assertGreaterEqual(T.contrast(getattr(T, name), ground), TEXT_MIN, f"{name} on {ground}")

    def test_labels_on_filled_marks(self):
        for fill in (T.INCREASE, T.DECREASE, T.INK):
            self.assertGreaterEqual(T.contrast(T.text_on(fill), fill), TEXT_MIN, fill)

    def test_mark_contrast(self):
        for name in ("INK", "INCREASE", "DECREASE", "DEMAND", "BORDER"):
            for ground in (T.PAPER, T.TILE):
                self.assertGreaterEqual(T.contrast(getattr(T, name), ground), MARK_MIN, f"{name} on {ground}")

    def test_grayscale_separation(self):
        for a, b in T.MEANINGFUL_PAIRS:
            gap = abs(T.lightness(getattr(T, a)) - T.lightness(getattr(T, b)))
            self.assertGreaterEqual(gap, GRAY_MIN, f"{a} and {b} differ by {gap:.1f} L* in grayscale")

    def test_color_vision_separation(self):
        for a, b in T.MEANINGFUL_PAIRS:
            for kind in T.CVD:
                gap = T.difference(getattr(T, a), getattr(T, b), kind)
                self.assertGreaterEqual(gap, CVD_MIN, f"{a} and {b} under {kind}: {gap:.1f}")

    def test_every_pair_has_a_second_channel(self):
        for pair, channel in T.MEANINGFUL_PAIRS.items():
            self.assertTrue(channel.strip(), pair)


if __name__ == "__main__":
    unittest.main()
