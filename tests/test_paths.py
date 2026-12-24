"""Tests for paths.py — dev checkout vs RMSV.app bundle, macOS vs Windows data folders."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import capture  # noqa: E402
import ocr_burmese  # noqa: E402
import panel_core  # noqa: E402
import paths  # noqa: E402
import translator  # noqa: E402
import tts_nara  # noqa: E402
import web_gui  # noqa: E402


class DevCheckoutTests(unittest.TestCase):
    def test_dev_checkout_is_not_bundled(self):
        self.assertFalse(paths.is_bundled({}))
        self.assertFalse(paths.is_bundled({"RMSV_BUNDLED": "0"}))
        self.assertFalse(paths.is_bundled({"RMSV_BUNDLED": "false"}))

    def test_dev_paths_are_under_the_project_root(self):
        env: dict = {}
        self.assertEqual(paths.code_root(), ROOT)
        self.assertEqual(paths.resource_root(env), ROOT)
        self.assertEqual(paths.data_dir(env), ROOT)
        self.assertEqual(paths.models_dir(env), ROOT / "models")
        self.assertEqual(paths.vendor_dir(env), ROOT / "vendor")
        self.assertEqual(paths.web_dir(), ROOT / "web")
        self.assertEqual(paths.settings_path(env), ROOT / "radio.json")
        self.assertEqual(paths.region_path(env), ROOT / "region.json")
        self.assertEqual(paths.toggle_path(env), ROOT / "toggle.json")
        self.assertEqual(paths.data_file("x.json", env), ROOT / "x.json")

    def test_app_identity(self):
        self.assertEqual(paths.APP_NAME, "RMSV")
        parts = paths.APP_VERSION.split(".")
        self.assertEqual(len(parts), 3)
        self.assertTrue(all(p.isdigit() for p in parts), paths.APP_VERSION)


class EnvOverrideTests(unittest.TestCase):
    def test_data_dir_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"RMSV_DATA_DIR": str(Path(tmp) / "data")}
            self.assertEqual(paths.data_dir(env), (Path(tmp) / "data").resolve())
            self.assertEqual(paths.settings_path(env), (Path(tmp) / "data").resolve() / "radio.json")

    def test_resource_root_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"RMSV_RESOURCE_ROOT": tmp}
            self.assertEqual(paths.resource_root(env), Path(tmp).resolve())
            self.assertEqual(paths.models_dir(env), Path(tmp).resolve() / "models")
            self.assertEqual(paths.vendor_dir(env), Path(tmp).resolve() / "vendor")

    def test_log_dir_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"RMSV_LOG_DIR": tmp}
            self.assertEqual(paths.frame_log_path(env), Path(tmp).resolve() / "frame.log")
            self.assertEqual(paths.web_log_path(env), Path(tmp).resolve() / "web_gui.log")

    def test_bundled_flag_accepts_truthy_values(self):
        for value in ("1", "true", "TRUE", "yes", "on"):
            self.assertTrue(paths.is_bundled({"RMSV_BUNDLED": value}), value)
        for value in ("0", "false", "no", "off"):
            self.assertFalse(paths.is_bundled({"RMSV_BUNDLED": value}), value)


class BundledTests(unittest.TestCase):
    def test_macos_bundle_uses_application_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"RMSV_BUNDLED": "1"}
            got = paths.data_dir(env, platform="darwin", home=tmp)
            self.assertEqual(got, Path(tmp) / "Library" / "Application Support" / "RMSV")
            self.assertEqual(paths.settings_path(env, platform="darwin", home=tmp), got / "radio.json")
            self.assertEqual(paths.region_path(env, platform="darwin", home=tmp), got / "region.json")
            self.assertEqual(paths.toggle_path(env, platform="darwin", home=tmp), got / "toggle.json")

    def test_windows_bundle_uses_appdata(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"RMSV_BUNDLED": "1", "APPDATA": str(Path(tmp) / "Roaming")}
            got = paths.data_dir(env, platform="win32", home=tmp)
            self.assertEqual(got, Path(tmp) / "Roaming" / "RMSV")
            # without APPDATA: fall back to <home>/AppData/Roaming
            got = paths.data_dir({"RMSV_BUNDLED": "1"}, platform="win32", home=tmp)
            self.assertEqual(got, Path(tmp) / "AppData" / "Roaming" / "RMSV")

    def test_linux_bundle_uses_xdg_data_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = paths.data_dir({"RMSV_BUNDLED": "1", "XDG_DATA_HOME": tmp}, platform="linux", home=tmp)
            self.assertEqual(got, Path(tmp) / "RMSV")
            got = paths.data_dir({"RMSV_BUNDLED": "1"}, platform="linux", home=tmp)
            self.assertEqual(got, Path(tmp) / ".local" / "share" / "RMSV")

    def test_bundle_resource_root_is_the_resources_folder(self):
        env = {"RMSV_BUNDLED": "1"}
        self.assertEqual(paths.resource_root(env), paths.CODE_ROOT.parent)
        self.assertEqual(paths.models_dir(env), paths.CODE_ROOT.parent / "models")
        self.assertEqual(paths.vendor_dir(env), paths.CODE_ROOT.parent / "vendor")

    def test_data_dir_override_beats_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"RMSV_BUNDLED": "1", "RMSV_DATA_DIR": str(Path(tmp) / "custom")}
            self.assertEqual(paths.data_dir(env, platform="darwin", home=tmp), (Path(tmp) / "custom").resolve())

    def test_log_dir_by_platform(self):
        self.assertEqual(paths.log_dir({}, platform="darwin"), Path("/tmp"))
        self.assertEqual(paths.log_dir({}, platform="linux"), Path("/tmp"))
        self.assertEqual(paths.frame_log_path({}, platform="darwin"), Path("/tmp/frame.log"))
        self.assertEqual(paths.log_dir({}, platform="win32"), Path(tempfile.gettempdir()))


class EnsureDataDirTests(unittest.TestCase):
    def test_creates_nested_data_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "Application Support" / "RMSV"
            env = {"RMSV_DATA_DIR": str(target)}
            self.assertFalse(target.exists())
            self.assertEqual(paths.ensure_data_dir(env), target.resolve())
            self.assertTrue(target.is_dir())


class ModuleWiringTests(unittest.TestCase):
    def test_modules_use_paths(self):
        self.assertEqual(capture.REGION_FILE, paths.region_path())
        self.assertEqual(capture.TOGGLE_FILE, paths.toggle_path())
        self.assertEqual(capture.DEFAULT_OUT, paths.data_dir() / "captures")
        self.assertEqual(panel_core.ROOT, paths.code_root())
        self.assertEqual(panel_core.WATCH, paths.code_root() / "watch.py")
        self.assertEqual(web_gui.SETTINGS, paths.settings_path())
        self.assertEqual(web_gui.REGION, paths.region_path())
        self.assertEqual(web_gui.INDEX, paths.web_dir() / "index.html")
        self.assertEqual(web_gui.LOG_PATH, paths.frame_log_path())
        self.assertEqual(translator.DEFAULT_MODEL,
                         paths.models_dir() / "voxnexus-mt" / "VoxNexus-MT-0.6B-Q4_0.gguf")
        self.assertEqual(translator.DEFAULT_BIN,
                         paths.vendor_dir() / "voxnexus-mt" / "bin" / "voxnexus-mt-cli")
        self.assertEqual(tts_nara.NARA_DIR, paths.models_dir() / "nara-mini-v1")
        self.assertEqual(ocr_burmese.MODEL_DIR, paths.models_dir() / "burvision")
        self.assertEqual(ocr_burmese.PADDLEOCR_DIR, paths.models_dir() / "PaddleOCR")

    def test_save_settings_creates_missing_parent_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "new" / "dir" / "radio.json"
            self.assertTrue(panel_core.save_settings({"speed": 1.3}, target))
            self.assertTrue(target.is_file())
            self.assertEqual(panel_core.load_settings(target)["speed"], 1.3)

    def test_capture_region_file_creates_missing_parent_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sub" / "region.json"
            with mock.patch.object(capture, "REGION_FILE", target):
                capture.save_region((10, 20, 300, 100))
                self.assertEqual(capture.load_region(), (10, 20, 300, 100))
                capture.save_toggle_pos((5, 6))
                capture.save_rect_visible(False)
                self.assertEqual(capture.load_toggle_pos(), (5, 6))
                self.assertIs(capture.load_rect_visible(), False)
            self.assertTrue(target.is_file())


class AppMetadataTests(unittest.TestCase):
    def test_app_metadata_constants(self):
        self.assertEqual(paths.APP_NAME, "RMSV")
        self.assertEqual(paths.DEVELOPER, "Ko Win Htike")
        self.assertTrue(paths.SUPPORT_URL.startswith("https://"))
        self.assertTrue(paths.SUPPORT_URL.endswith("/"))
        self.assertEqual([name for name, _url in paths.SOCIAL_LINKS],
                         ["GitHub", "TikTok", "YouTube", "Facebook", "Telegram"])
        self.assertTrue(all(url.startswith("https://") for _name, url in paths.SOCIAL_LINKS))


if __name__ == "__main__":
    unittest.main()
