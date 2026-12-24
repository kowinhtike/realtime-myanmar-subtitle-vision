"""Tests for scripts/collect_licenses.py (no real venv needed — fake dist-info folders)."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_collect():
    spec = importlib.util.spec_from_file_location("collect_licenses", ROOT / "scripts" / "collect_licenses.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collect = _load_collect()


def _make_dist(site: Path, folder: str, meta: str, files: list[str] | None = None) -> Path:
    dist = site / folder
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text(meta, encoding="utf-8")
    record = "".join(f"{name},,\n" for name in (files or []))
    (dist / "RECORD").write_text(record, encoding="utf-8")
    return dist


class CollectLicensesTests(unittest.TestCase):
    def test_collects_licence_files_skips_dev_packages_and_adds_notices(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            site = base / "site-packages"
            site.mkdir()
            demo = _make_dist(
                site, "demo_pkg-1.2.3.dist-info",
                "Metadata-Version: 2.1\nName: Demo_Pkg\nVersion: 1.2.3\nLicense: MIT\n"
                "Project-URL: Homepage, https://example.com/demo\n",
                ["demo_pkg-1.2.3.dist-info/LICENSE"],
            )
            (demo / "LICENSE").write_text("MIT text\n", encoding="utf-8")
            _make_dist(site, "pip-24.0.dist-info",
                       "Metadata-Version: 2.1\nName: pip\nVersion: 24.0\nLicense: MIT\n")
            _make_dist(site, "espeakng_loader-0.2.dist-info",
                       "Metadata-Version: 2.1\nName: espeakng-loader\nVersion: 0.2\n")
            out = base / "out"
            out.mkdir()
            (out / "stale.txt").write_text("old", encoding="utf-8")
            (out / "keep.md").write_text("keep", encoding="utf-8")

            count = collect.collect(site, out)

            self.assertEqual(count, 2)
            self.assertFalse((out / "stale.txt").exists())
            self.assertTrue((out / "keep.md").exists())
            self.assertEqual((out / "Demo_Pkg-1.2.3-LICENSE.txt").read_text(encoding="utf-8"), "MIT text\n")
            self.assertTrue((out / "espeakng-loader-0.2-NOTICE.txt").read_text(encoding="utf-8")
                            .startswith("Bundles libespeak-ng"))
            table = (out / "THIRD-PARTY.md").read_text(encoding="utf-8")
            self.assertIn("| Demo_Pkg | 1.2.3 | MIT | https://example.com/demo |", table)
            self.assertIn("| espeakng-loader | 0.2 | GPL-3.0-or-later (espeak-ng) | "
                          "https://github.com/espeak-ng/espeak-ng |", table)
            self.assertNotIn("| pip |", table)
            self.assertIn("2 packages", table)

    def test_helpers_normalise_names(self):
        self.assertEqual(collect.norm_key("HuggingFace_Hub"), "huggingface-hub")
        self.assertEqual(collect.norm_key("hf.xet"), "hf-xet")
        self.assertEqual(collect.safe_name("foo bar/baz"), "foo-bar-baz")


if __name__ == "__main__":
    unittest.main()
