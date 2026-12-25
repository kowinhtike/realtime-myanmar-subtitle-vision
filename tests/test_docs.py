"""Tests for the docs/ landing page (GitHub Pages) — content, links and local assets."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
HTML = DOCS / "index.html"
PAGES_URL = "https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/"
RELEASE_URL = "https://github.com/kowinhtike/realtime-myanmar-subtitle-vision/releases/latest"


class LandingPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = HTML.read_text(encoding="utf-8")

    def test_sections_and_nav_anchors(self):
        for marker in ('id="guide"', 'id="shots"', 'id="how"', 'id="download"', 'id="faq"',
                       'id="support"', 'id="licences"', 'href="#guide"', 'href="#download"',
                       'href="#faq"', 'href="#support"'):
            self.assertIn(marker, self.html)

    def test_bilingual_toggle_and_meta(self):
        for marker in ('<body class="lang-my">', 'id="langMy"', 'id="langEn"',
                       'class="my"', 'class="en"', 'rmsv.landing.lang',
                       'rel="canonical"', PAGES_URL, "og:image", "twitter:card"):
            self.assertIn(marker, self.html)

    def test_download_and_support_links(self):
        for marker in (RELEASE_URL, "RMSV-1.0.0.dmg", "f5393144", "Open Anyway",
                       "RMSV-1.0.0-win64.zip", "6fb6f850", "918,166,902",
                       "Windows 10/11", "SmartScreen", "Run anyway",
                       "releases/download/v1.0.0/RMSV-1.0.0.dmg",
                       "releases/download/v1.0.0/RMSV-1.0.0-win64.zip",
                       "https://donate-win.netlify.app/", "Ko Win Htike",
                       "https://github.com/kowinhtike", "tiktok.com/@itbywinhtikeofficial",
                       "youtube.com/@itbywinhtikeofficial", "facebook.com/share/19mqnRka3D",
                       "t.me/winailab", "Powered by VoxNexus", "MIT © 2026 Ko Win Htike",
                       "CC BY-NC-SA 4.0"):
            self.assertIn(marker, self.html)

    def test_real_usage_screenshot(self):
        self.assertIn("shot-real.jpg", self.html)
        self.assertIn("REAL USAGE", self.html)
        self.assertIn("တကယ်သုံးနေစဉ်", self.html)
        # social preview (og:image / twitter:image) + hero use the project preview picture
        self.assertIn("shot-preview.jpg", self.html.split("</head>")[0])
        self.assertIn('src="shot-preview.jpg"', self.html)
        self.assertIn("shot-panel.jpg", self.html)  # App UI picture in the gallery
        # second real-usage shot: Korean drama in Telegram with မြန်မာ subtitles (မြန်မာ OCR)
        self.assertIn("shot-real-my.jpg", self.html)
        self.assertIn("Telegram", self.html)
        self.assertIn("Korea", self.html)

    def test_four_real_usage_kinds(self):
        # ③ word-by-word YouTube auto-captions and ④ creator-uploaded captions complete the
        # "any Burmese or English subtitle on screen is read aloud in Burmese" showcase.
        grid = self.html.split('class="real-grid', 1)[1].split("</div>", 1)[0]
        for shot in ("shot-real.jpg", "shot-real-my.jpg", "shot-real-words.jpg", "shot-real-wwdc.jpg"):
            self.assertIn(f'href="{shot}"', grid)
            self.assertIn(f'src="{shot}"', grid)
        for marker in ("Elon Musk", "word-by-word", "WWDC24", "creator-uploaded",
                       "စာတစ်လုံးချင်း", "ဘယ်လို subtitle မျိုးမဆို", "ANY SUBTITLE ON SCREEN",
                       "class=\"real-lead", "kinds"):
            self.assertIn(marker, self.html)

    def test_guide_and_faq_content(self):
        self.assertGreaterEqual(self.html.count("<details"), 7)  # FAQ entries
        for marker in ("Screen Recording", "OCR engine", "Latest Subtitle", "removable volume",
                       "Allow Screen Recording", "Re-check", "README", "PLATFORMS.md",
                       "COLOUR", "GET", "Auto → White → Yellow", "6-row", "COLOUR/GET"):
            self.assertIn(marker, self.html)

    def test_local_images_exist(self):
        refs = set(re.findall(r'(?:src|href)="([^"#:]+\.(?:png|jpg|jpeg|svg|webp))"', self.html))
        for shot in ("icon.png", "shot-preview.jpg", "shot-real.jpg", "shot-real-my.jpg", "shot-real-words.jpg",
                     "shot-real-wwdc.jpg", "shot-panel.jpg", "shot-guide.jpg", "shot-about.jpg"):
            self.assertIn(shot, refs)
        for ref in refs:
            self.assertTrue((DOCS / ref).is_file(), f"missing docs/{ref}")

    def test_self_contained_no_external_scripts(self):
        self.assertNotIn("<script src=", self.html)
        self.assertNotIn("@import", self.html)
        self.assertNotIn("fonts.googleapis", self.html)


if __name__ == "__main__":
    unittest.main()
