"""Tests for scripts/build_app.py — bundle layout helpers (no real build, no codesign/hdiutil)."""

from __future__ import annotations

import importlib.util
import os
import plistlib
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_build():
    spec = importlib.util.spec_from_file_location("rmsv_build_app", ROOT / "scripts" / "build_app.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


build = _load_build()


class PlistTests(unittest.TestCase):
    def test_plist_has_the_required_app_keys(self):
        info = build.plist_dict("1.2.3")
        self.assertEqual(info["CFBundleName"], "RMSV")
        self.assertEqual(info["CFBundleDisplayName"], "RMSV")
        self.assertEqual(info["CFBundleExecutable"], "RMSV")
        self.assertEqual(info["CFBundleIconFile"], "icon.icns")
        self.assertEqual(info["CFBundlePackageType"], "APPL")
        self.assertEqual(info["CFBundleShortVersionString"], "1.2.3")
        self.assertEqual(info["CFBundleVersion"], "1.2.3")
        self.assertTrue(info["CFBundleIdentifier"].startswith("com."))
        self.assertTrue(info["NSHighResolutionCapable"])
        self.assertEqual(info["NSPrincipalClass"], "NSApplication")
        self.assertTrue(info["NSAppTransportSecurity"]["NSAllowsLocalNetworking"])
        self.assertEqual(info["LSMinimumSystemVersion"], build.MIN_MACOS)

    def test_write_plist_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Contents" / "Info.plist"
            build.write_plist(path)
            loaded = plistlib.loads(path.read_bytes())
            self.assertEqual(loaded["CFBundleShortVersionString"], build.paths.APP_VERSION)

    def test_launcher_script_points_at_the_bundled_python(self):
        script = build.launcher_script()
        self.assertTrue(script.startswith("#!/bin/sh\n"))
        self.assertIn("RMSV_BUNDLED=1", script)
        self.assertIn('PYTHONHOME="$RES/python"', script)
        self.assertIn('"$RES/python/bin/python3.13" -u "$RES/app/launcher.py"', script)
        self.assertIn("exec ", script)
        self.assertIn("RMSV_RESOURCE_ROOT", script)


class IconTests(unittest.TestCase):
    def test_make_icns_writes_all_iconset_sizes(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            png = tmpdir / "icon_1024.png"
            Image.new("RGBA", (1024, 1024), (200, 30, 40, 255)).save(png)
            out = tmpdir / "icon.icns"
            calls = []

            def fake_run(cmd, **kw):
                calls.append(cmd)
                out.write_bytes(b"icns")

            build.make_icns(png, out, tmpdir, run_fn=fake_run)
            iconset = tmpdir / "icon.iconset"
            expected = {"icon_16x16.png": 16, "icon_16x16@2x.png": 32, "icon_32x32.png": 32,
                        "icon_32x32@2x.png": 64, "icon_128x128.png": 128, "icon_128x128@2x.png": 256,
                        "icon_256x256.png": 256, "icon_256x256@2x.png": 512, "icon_512x512.png": 512,
                        "icon_512x512@2x.png": 1024}
            self.assertEqual({p.name for p in iconset.iterdir()}, set(expected))
            for name, size in expected.items():
                with Image.open(iconset / name) as im:
                    self.assertEqual(im.size, (size, size), name)
            self.assertEqual(calls, [["iconutil", "-c", "icns", str(iconset), "-o", str(out)]])
            self.assertTrue(out.is_file())


class CopySitePackagesTests(unittest.TestCase):
    def test_prunes_caches_tests_dev_packages_and_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "site-packages"
            dest = Path(tmp) / "out"
            files = [
                "numpy/__init__.py", "numpy/core.py", "numpy/testing/__init__.py",
                "numpy/tests/test_core.py", "numpy/__pycache__/core.cpython-313.pyc",
                "paddle/base.py", "paddle/include/paddle.h", "paddle/include/sub/x.h",
                "paddle/libs/libpaddle.so", "paddle/tests/test_a.py",
                "pip/__init__.py", "pip-26.3.dist-info/METADATA",
                "huggingface_hub/__init__.py", "huggingface_hub-0.34.dist-info/METADATA",
                "hf_xet/__init__.py", "hf_xet-1.8.dist-info/METADATA",
                "wheel/__init__.py", "wheel-0.45.dist-info/METADATA",
                "PIL/Image.py", "pillow-13.0.dist-info/METADATA",
                "loose.pyc", "objc/__init__.py",
            ]
            for rel in files:
                path = src / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x", encoding="utf-8")
            build.copy_site_packages(src, dest)
            copied = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
            self.assertIn("numpy/__init__.py", copied)
            self.assertIn("numpy/core.py", copied)
            self.assertIn("numpy/testing/__init__.py", copied)  # "testing" is not "tests"
            self.assertIn("paddle/base.py", copied)
            self.assertIn("paddle/libs/libpaddle.so", copied)
            self.assertIn("PIL/Image.py", copied)
            self.assertIn("pillow-13.0.dist-info/METADATA", copied)
            self.assertIn("objc/__init__.py", copied)
            for gone in ("numpy/tests/test_core.py", "numpy/__pycache__/core.cpython-313.pyc",
                         "paddle/include/paddle.h", "paddle/include/sub/x.h",
                         "paddle/tests/test_a.py", "pip/__init__.py", "pip-26.3.dist-info/METADATA",
                         "huggingface_hub/__init__.py", "huggingface_hub-0.34.dist-info/METADATA",
                         "hf_xet/__init__.py", "hf_xet-1.8.dist-info/METADATA",
                         "wheel/__init__.py", "wheel-0.45.dist-info/METADATA", "loose.pyc"):
                self.assertNotIn(gone, copied)


class CopyPythonTests(unittest.TestCase):
    def _make_base(self, root: Path) -> None:
        (root / "bin").mkdir(parents=True)
        (root / "bin" / "python3.13").write_text("#!/bin/sh\n", encoding="utf-8")
        (root / "bin" / "python3.13").chmod(0o755)
        (root / "bin" / "python3").symlink_to("python3.13")
        (root / "bin" / "python").symlink_to("python3.13")
        (root / "bin" / "pip").write_text("#!/bin/sh\n", encoding="utf-8")
        (root / "bin" / "idle3").write_text("#!/bin/sh\n", encoding="utf-8")
        (root / "lib" / "python3.13" / "site-packages").mkdir(parents=True)
        (root / "lib" / "python3.13" / "site-packages" / "old.py").write_text("x", encoding="utf-8")
        (root / "lib" / "python3.13" / "idlelib").mkdir()
        (root / "lib" / "python3.13" / "idlelib" / "x.py").write_text("x", encoding="utf-8")
        (root / "lib" / "python3.13" / "ensurepip").mkdir()
        (root / "lib" / "python3.13" / "ensurepip" / "x.py").write_text("x", encoding="utf-8")
        (root / "lib" / "python3.13" / "venv").mkdir()
        (root / "lib" / "python3.13" / "venv" / "x.py").write_text("x", encoding="utf-8")
        (root / "lib" / "python3.13" / "os.py").write_text("x", encoding="utf-8")
        (root / "lib" / "python3.13" / "__pycache__").mkdir()
        (root / "lib" / "python3.13" / "__pycache__" / "os.pyc").write_bytes(b"x")
        (root / "lib" / "libpython3.13.dylib").write_bytes(b"dylib")
        (root / "include" / "python3.13").mkdir(parents=True)
        (root / "include" / "python3.13" / "Python.h").write_text("x", encoding="utf-8")
        (root / "share" / "man").mkdir(parents=True)
        (root / ".extracted").write_text("x", encoding="utf-8")

    def test_copies_a_relocatable_python_with_the_venv_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            base = tmpdir / "base"
            self._make_base(base)
            venv_site = tmpdir / "venv-site"
            (venv_site / "numpy").mkdir(parents=True)
            (venv_site / "numpy" / "__init__.py").write_text("x", encoding="utf-8")
            (venv_site / "pip").mkdir()
            (venv_site / "pip" / "__init__.py").write_text("x", encoding="utf-8")
            dest = tmpdir / "out" / "python"
            build.copy_python(base, venv_site, dest)

            self.assertTrue((dest / "bin" / "python3.13").is_file())
            self.assertTrue(os.access(dest / "bin" / "python3.13", os.X_OK))
            self.assertEqual(os.readlink(dest / "bin" / "python3"), "python3.13")
            self.assertTrue((dest / "lib" / "libpython3.13.dylib").is_file())
            self.assertTrue((dest / "lib" / "python3.13" / "os.py").is_file())
            self.assertTrue((dest / "lib" / "python3.13" / "site-packages" / "numpy" / "__init__.py").is_file())
            for gone in ("bin/pip", "bin/idle3", "lib/python3.13/site-packages/old.py",
                         "lib/python3.13/idlelib/x.py", "lib/python3.13/ensurepip/x.py",
                         "lib/python3.13/venv/x.py", "lib/python3.13/__pycache__/os.pyc",
                         "include/python3.13/Python.h", "share/man", ".extracted",
                         "lib/python3.13/site-packages/pip/__init__.py"):
                self.assertFalse((dest / gone).exists(), gone)

    def test_missing_base_python_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                build.copy_python(Path(tmp) / "nope", Path(tmp), Path(tmp) / "out")


class DefaultBasePythonTests(unittest.TestCase):
    def test_env_override_wins(self):
        old = os.environ.get("RMSV_BASE_PYTHON")
        os.environ["RMSV_BASE_PYTHON"] = "/opt/py313"
        try:
            self.assertEqual(build.default_base_python(), "/opt/py313")
        finally:
            if old is None:
                os.environ.pop("RMSV_BASE_PYTHON", None)
            else:
                os.environ["RMSV_BASE_PYTHON"] = old

    def test_default_is_venv_base_prefix(self):
        old = os.environ.pop("RMSV_BASE_PYTHON", None)
        try:
            self.assertEqual(build.default_base_python(), sys.base_prefix)
        finally:
            if old is not None:
                os.environ["RMSV_BASE_PYTHON"] = old


class CopyModelsTests(unittest.TestCase):
    def _make_models(self, root: Path) -> None:
        for name, rel in (("burvision", "v6small_w1280.yml"), ("nara-mini-v1", "onnx/shoon/voice.json"),
                          ("voxnexus-mt", "VoxNexus-MT-0.6B-Q4_0.gguf")):
            path = root / "models" / name / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x", encoding="utf-8")
        paddle = root / "models" / "PaddleOCR"
        for rel in ("ppocr/__init__.py", "tools/x.py", "configs/a.yml", "docs/big.md", "doc/big.md",
                    "tests/test_a.py", "deploy/x.py", "benchmark/x.py", "LICENSE", "README.md"):
            path = paddle / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x", encoding="utf-8")

    def test_copies_models_and_prunes_paddleocr_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj"
            self._make_models(root)
            dest = Path(tmp) / "bundle" / "models"
            build.copy_models(root, dest)
            for name in ("burvision/v6small_w1280.yml", "nara-mini-v1/onnx/shoon/voice.json",
                         "voxnexus-mt/VoxNexus-MT-0.6B-Q4_0.gguf", "PaddleOCR/ppocr/__init__.py",
                         "PaddleOCR/tools/x.py", "PaddleOCR/configs/a.yml", "PaddleOCR/LICENSE"):
                self.assertTrue((dest / name).is_file(), name)
            for gone in ("PaddleOCR/docs/big.md", "PaddleOCR/doc/big.md", "PaddleOCR/tests/test_a.py",
                         "PaddleOCR/deploy/x.py", "PaddleOCR/benchmark/x.py"):
                self.assertFalse((dest / gone).exists(), gone)

    def test_missing_model_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as ctx:
                build.copy_models(Path(tmp), Path(tmp) / "out")
            self.assertIn("missing models", str(ctx.exception))


class CopyVendorTests(unittest.TestCase):
    def test_copies_engine_and_keeps_it_executable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "proj"
            binp = root / "vendor" / "voxnexus-mt" / "bin" / "voxnexus-mt-cli"
            binp.parent.mkdir(parents=True)
            binp.write_bytes(b"bin")
            binp.chmod(0o644)
            lib = root / "vendor" / "voxnexus-mt" / "lib"
            lib.mkdir(parents=True)
            (lib / "libllama.1.dylib").write_bytes(b"lib")
            (lib / "libllama.dylib").symlink_to("libllama.1.dylib")
            (root / "vendor" / "voxnexus-mt" / "src").mkdir()
            (root / "vendor" / "voxnexus-mt" / "src" / "main.cpp").write_text("x", encoding="utf-8")
            dest = Path(tmp) / "out"
            build.copy_vendor(root, dest)
            out_bin = dest / "bin" / "voxnexus-mt-cli"
            self.assertTrue(out_bin.is_file())
            self.assertTrue(out_bin.stat().st_mode & stat.S_IXUSR)
            self.assertTrue((dest / "lib" / "libllama.1.dylib").is_file())
            self.assertEqual(os.readlink(dest / "lib" / "libllama.dylib"), "libllama.1.dylib")
            self.assertFalse((dest / "src").exists())

    def test_missing_engine_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                build.copy_vendor(Path(tmp), Path(tmp) / "out")


class CopyAppFilesTests(unittest.TestCase):
    def test_copies_sources_backends_web_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "app"
            build.copy_app_files(ROOT, dest)
            for name in ("launcher.py", "paths.py", "watch.py", "web_gui.py", "panel_core.py",
                         "backends/__init__.py", "backends/overlay_mac.py", "web/index.html",
                         "assets/icon_1024.png", "LICENSE"):
                self.assertTrue((dest / name).is_file(), name)
            self.assertFalse((dest / "tests").exists())
            self.assertFalse((dest / "scripts").exists())
            self.assertFalse(any(p.name == "__pycache__" for p in dest.rglob("__pycache__")))


class ReadMeTests(unittest.TestCase):
    def test_read_me_has_burmese_and_english_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "READ ME FIRST.txt"
            build.write_read_me(path, "1.0.0")
            text = path.read_text(encoding="utf-8")
            self.assertIn("RMSV — Realtime Myanmar Subtitle Vision 1.0.0", text)
            self.assertIn("Applications", text)
            self.assertIn("Open Anyway", text)
            self.assertIn("Allow Screen Recording", text)
            self.assertIn("Quit app", text)
            self.assertIn("မြန်မာ", text)
            self.assertIn("LICENSES", text)


class RemoveTreeTests(unittest.TestCase):
    def test_removes_nested_tree_and_symlinks_without_following(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            outside = base / "outside"
            outside.mkdir()
            (outside / "keep.txt").write_text("keep", encoding="utf-8")
            tree = base / "tree"
            (tree / "a" / "b").mkdir(parents=True)
            (tree / "a" / "b" / "f.txt").write_text("x", encoding="utf-8")
            (tree / "link").symlink_to(outside)
            build.remove_tree(tree)
            self.assertFalse(tree.exists())
            self.assertTrue((outside / "keep.txt").is_file())
            build.remove_tree(tree)  # missing path is a no-op
            build.remove_tree(base / "missing")


class SizeHelperTests(unittest.TestCase):
    def test_dir_size_human_and_sha256(self):
        import hashlib

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "a.bin").write_bytes(b"x" * 100)
            (base / "sub").mkdir()
            (base / "sub" / "b.bin").write_bytes(b"y" * 50)
            self.assertEqual(build.dir_size(base), 150)
            self.assertEqual(build.human(150), "150 B")
            self.assertEqual(build.human(2048), "2.0 KB")
            self.assertEqual(build.human(3 * 1024 * 1024), "3.0 MB")
            self.assertEqual(build.sha256_file(base / "a.bin"),
                             hashlib.sha256(b"x" * 100).hexdigest())


if __name__ == "__main__":
    unittest.main()
