"""Tests for the subtitle-colour OCR glyph masks (white / yellow / picked #rrggbb).

The line splitter used to look only for white, colourless glyphs, so yellow/gold Burmese
movie subtitles were missed. The masks now know a white class and a yellow class; "auto"
accepts both, "white" / "yellow" restrict to one, and a #rrggbb picked from the screen with
the eyedropper matches glyphs near that colour. No Paddle model is loaded here.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

import ocr_burmese  # noqa: E402
import panel_core  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
WHITE_FIXTURE = FIXTURES / "subtitle_sample.png"  # two white subtitle lines
YELLOW_FIXTURE = FIXTURES / "subtitle_yellow_sample.jpg"  # pale yellow Burmese subtitle on video


def _frame(lines: list[tuple[str, tuple[int, int, int]]], width: int = 900, height: int = 220) -> np.ndarray:
    """Bright warm 'video' background with a dark subtitle box and coloured text lines (BGR)."""
    import cv2

    img = np.zeros((height, width, 3), np.uint8)
    img[:, :] = (40, 120, 200)  # bright warm scene: fails the white and the yellow glyph tests
    cv2.rectangle(img, (60, 20), (width - 60, height - 20), (18, 18, 18), -1)
    for index, (text, rgb) in enumerate(lines):
        y = 85 + index * 80
        for i, ch in enumerate(text):
            cv2.putText(img, ch, (120 + i * 30, y), cv2.FONT_HERSHEY_SIMPLEX, 1.0, rgb[::-1], 3)  # RGB -> BGR
    return img


WHITE = (255, 255, 255)
YELLOW = (255, 230, 0)


class ColourSettingTests(unittest.TestCase):
    def test_normalize_colour_accepts_presets_and_hex(self):
        self.assertEqual(panel_core.normalize_colour("auto"), "auto")
        self.assertEqual(panel_core.normalize_colour("WHITE"), "white")
        self.assertEqual(panel_core.normalize_colour(" yellow "), "yellow")
        self.assertEqual(panel_core.normalize_colour("#FFe000"), "#ffe000")
        self.assertEqual(panel_core.normalize_colour("#abc"), "#aabbcc")  # short hex expanded
        self.assertEqual(panel_core.normalize_colour("klingon"), "auto")  # unknown -> Auto
        self.assertEqual(panel_core.normalize_colour(None), "auto")

    def test_is_colour_validates_strictly(self):
        for good in ("auto", "white", "yellow", "#abc", "#FFe000", " YELLOW "):
            self.assertTrue(panel_core.is_colour(good), good)
        for bad in ("klingon", "#12", "#12345", "rgb(1,2,3)", "", None, "whiteish"):
            self.assertFalse(panel_core.is_colour(bad), bad)


class ColourMaskTests(unittest.TestCase):
    def test_auto_reads_white_and_yellow_glyphs(self):
        both = _frame([("WHITE LINE", WHITE), ("YELLOW LINE", YELLOW)])
        boxes = ocr_burmese.split_lines(both)  # default colour = auto
        self.assertEqual(boxes, ocr_burmese.split_lines(both, colour="auto"))
        self.assertEqual(len(boxes), 2)  # one box per line, top to bottom
        self.assertLess(boxes[0][0], boxes[1][0])

    def test_white_mode_ignores_yellow_and_yellow_mode_ignores_white(self):
        both = _frame([("WHITE LINE", WHITE), ("YELLOW LINE", YELLOW)])
        white = ocr_burmese.split_lines(both, colour="white")
        yellow = ocr_burmese.split_lines(both, colour="yellow")
        self.assertEqual(len(white), 1)
        self.assertEqual(len(yellow), 1)
        self.assertLess(white[0][0], yellow[0][0])  # white box = top line, yellow box = bottom line
        self.assertGreater(yellow[0][0], white[0][1])  # the two boxes do not overlap

    def test_white_only_frame(self):
        img = _frame([("WHITE LINE", WHITE)])
        self.assertEqual(len(ocr_burmese.split_lines(img, colour="auto")), 1)
        self.assertEqual(len(ocr_burmese.split_lines(img, colour="white")), 1)
        self.assertEqual(ocr_burmese.split_lines(img, colour="yellow"), [])  # nothing yellow here

    def test_yellow_only_frame(self):
        img = _frame([("YELLOW LINE", YELLOW)])
        self.assertEqual(len(ocr_burmese.split_lines(img, colour="auto")), 1)
        self.assertEqual(len(ocr_burmese.split_lines(img, colour="yellow")), 1)
        self.assertEqual(ocr_burmese.split_lines(img, colour="white"), [])

    def test_picked_colour_matches_only_its_hue(self):
        both = _frame([("WHITE LINE", WHITE), ("YELLOW LINE", YELLOW)])
        picked_yellow = ocr_burmese.split_lines(both, colour="#ffe600")
        self.assertEqual(len(picked_yellow), 1)
        self.assertGreater(picked_yellow[0][0], 100)  # bottom (yellow) line only
        picked_white = ocr_burmese.split_lines(both, colour="#ffffff")  # picked a white pixel
        self.assertEqual(len(picked_white), 1)
        self.assertLess(picked_white[0][0], 100)  # top (white) line only: white class

    def test_dark_text_on_a_white_page_still_reads_in_auto_and_white(self):
        import cv2

        page = np.full((160, 900, 3), 245, np.uint8)
        for i, ch in enumerate("DARK TEXT ON PAGE"):
            cv2.putText(page, ch, (60 + i * 40, 100), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (20, 20, 20), 3)
        self.assertEqual(len(ocr_burmese.split_lines(page, colour="auto")), 1)
        self.assertEqual(len(ocr_burmese.split_lines(page, colour="white")), 1)
        self.assertEqual(ocr_burmese.split_lines(page, colour="yellow"), [])  # no yellow -> no read


class RealSampleTests(unittest.TestCase):
    def test_white_subtitle_sample(self):
        bgr = ocr_burmese.pil_to_bgr(Image.open(WHITE_FIXTURE))
        self.assertEqual(len(ocr_burmese.split_lines(bgr, colour="auto")), 2)
        self.assertEqual(len(ocr_burmese.split_lines(bgr, colour="white")), 2)
        self.assertEqual(ocr_burmese.split_lines(bgr, colour="yellow"), [])  # white text is not yellow

    def test_yellow_subtitle_sample(self):
        bgr = ocr_burmese.pil_to_bgr(Image.open(YELLOW_FIXTURE))
        auto = ocr_burmese.split_lines(bgr, colour="auto")
        self.assertEqual(len(auto), 1)
        y0, y1, x0, x1 = auto[0]
        self.assertGreater(y1 - y0, 30)  # one full subtitle line
        self.assertGreater(x1 - x0, 600)
        self.assertEqual(ocr_burmese.split_lines(bgr, colour="yellow"), auto)
        self.assertEqual(ocr_burmese.split_lines(bgr, colour="white"), [])  # old behaviour: missed
        picked = ocr_burmese.split_lines(bgr, colour="#f4f39e")  # colour of the pale yellow glyphs
        self.assertEqual(len(picked), 1)
        self.assertLessEqual(abs(picked[0][0] - y0), 6)


if __name__ == "__main__":
    unittest.main()
