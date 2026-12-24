"""Tests for scripts/setup.py — one-click setup / first-run check.

No models, no network, no cmake: every external effect (huggingface_hub, subprocess, Quartz)
is faked, and the checks run against temporary project roots.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_setup():
    spec = importlib.util.spec_from_file_location("rmsv_setup", ROOT / "scripts" / "setup.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses needs the module registered
    spec.loader.exec_module(module)
    return module


setup = _load_setup()


def make_project(root: Path, *, burvision=True, paddle=True, nara=True, vox=True, engine=True) -> None:
    """Create a fake project tree under root with the requested components present."""
    models = root / "models"
    if burvision:
        d = models / "burvision"
        d.mkdir(parents=True, exist_ok=True)
        for name in setup.BURVISION_FILES:
            (d / name).write_text("x", encoding="utf-8")
    if paddle:
        d = models / "PaddleOCR" / "ppocr"
        d.mkdir(parents=True, exist_ok=True)
        (d / "__init__.py").write_text("", encoding="utf-8")
    if nara:
        d = models / "nara-mini-v1"
        (d / "onnx" / "shoon").mkdir(parents=True, exist_ok=True)
        for name in setup.NARA_FILES:
            (d / name).write_text("x", encoding="utf-8")
    if vox:
        d = models / "voxnexus-mt"
        d.mkdir(parents=True, exist_ok=True)
        for name in setup.VOX_FILES:
            (d / name).write_text("x", encoding="utf-8")
    if engine:
        b = root / "vendor" / "voxnexus-mt" / "bin"
        b.mkdir(parents=True, exist_ok=True)
        cli = b / "voxnexus-mt-cli"
        cli.write_text("#!/bin/sh\n", encoding="utf-8")
        cli.chmod(cli.stat().st_mode | stat.S_IXUSR)
        lib = root / "vendor" / "voxnexus-mt" / "lib"
        lib.mkdir(parents=True, exist_ok=True)
        (lib / "libvoxnexus-mt.0.dylib").write_bytes(b"lib")


def quiet(fn, *args, **kwargs):
    """Call fn with stdout/stderr captured."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        result = fn(*args, **kwargs)
    return result, buf.getvalue()


class FakeHF:
    """Stands in for the huggingface_hub module."""

    def __init__(self, *, error: Exception | None = None):
        self.snapshots: list[dict] = []
        self.files: list[dict] = []
        self.error = error
        self.login_calls: list[dict] = []
        self.token: str | None = None

    def snapshot_download(self, **kwargs):
        self.snapshots.append(kwargs)
        return kwargs["local_dir"]

    def hf_hub_download(self, **kwargs):
        self.files.append(kwargs)
        if self.error is not None:
            raise self.error
        target = Path(kwargs["local_dir"]) / kwargs["filename"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x", encoding="utf-8")
        return str(target)

    def get_token(self):
        return self.token

    def login(self, **kwargs):
        self.login_calls.append(kwargs)


class GatedRepoError(Exception):
    pass


class StatusTests(unittest.TestCase):
    def test_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "a.txt").write_text("x", encoding="utf-8")
            self.assertEqual(setup.missing_files(base, ("a.txt", "b.txt", "sub/c.txt")), ["b.txt", "sub/c.txt"])
            self.assertEqual(setup.missing_files(base, ("a.txt",)), [])

    def test_all_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            statuses = {s.key: s for s in setup.collect_status(root, preflight=lambda: True, which=lambda n: "/bin/" + n)}
            for key in ("python", "venv", "tools", "burvision", "paddleocr", "nara", "voxnexus", "engine", "screen"):
                self.assertTrue(statuses[key].ok, key)
            self.assertTrue(setup.ready(list(statuses.values())))

    def test_reports_each_missing_component(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            (root / "models" / "nara-mini-v1" / "onnx" / "shoon" / "voice.json").unlink()
            for lib in (root / "vendor" / "voxnexus-mt" / "lib").iterdir():
                lib.unlink()
            (root / "models" / "voxnexus-mt" / "NOTICE").unlink()
            statuses = {s.key: s for s in setup.collect_status(root, preflight=lambda: True, which=lambda n: "/bin/" + n)}
            self.assertFalse(statuses["nara"].ok)
            self.assertIn("voice.json", statuses["nara"].detail)
            self.assertFalse(statuses["engine"].ok)
            self.assertFalse(statuses["voxnexus"].ok)
            self.assertIn("NOTICE", statuses["voxnexus"].detail)
            self.assertIn("huggingface.co", statuses["voxnexus"].hint)
            self.assertFalse(setup.ready(list(statuses.values())))

    def test_screen_recording_false_is_a_blocker_and_has_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            statuses = {s.key: s for s in setup.collect_status(root, preflight=lambda: False, which=lambda n: "/bin/" + n)}
            self.assertFalse(statuses["screen"].ok)
            self.assertIn("Privacy & Security", statuses["screen"].hint)
            self.assertFalse(setup.ready(list(statuses.values())))

    def test_screen_recording_unknown_is_not_a_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            statuses = {s.key: s for s in setup.collect_status(root, preflight=lambda: None, which=lambda n: "/bin/" + n)}
            self.assertFalse(statuses["screen"].required)
            self.assertTrue(setup.ready(list(statuses.values())))

    def test_missing_tools_are_not_a_blocker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            statuses = {s.key: s for s in setup.collect_status(root, preflight=lambda: True, which=lambda n: None)}
            self.assertFalse(statuses["tools"].ok)
            self.assertFalse(statuses["tools"].required)
            self.assertTrue(setup.ready(list(statuses.values())))

    def test_screen_recording_status_helper(self):
        self.assertIs(setup.screen_recording_status(lambda: True), True)
        self.assertIs(setup.screen_recording_status(lambda: 0), False)
        self.assertIsNone(setup.screen_recording_status(lambda: None))

        def boom():
            raise RuntimeError("no window server")

        self.assertIsNone(setup.screen_recording_status(boom))


class MainTests(unittest.TestCase):
    def test_check_returns_1_when_missing_and_0_when_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root, nara=False)
            code, out = quiet(setup.main, ["--check", "--root", str(root)], preflight=lambda: True)
            self.assertEqual(code, 1)
            self.assertIn("Not ready yet", out)
            self.assertIn("Nara Mini v1 TTS", out)

            make_project(root)
            code, out = quiet(setup.main, ["--check", "--root", str(root)], preflight=lambda: True)
            self.assertEqual(code, 0)
            self.assertIn("Ready", out)


class HFTests(unittest.TestCase):
    def test_download_burvision_and_nara(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hf = FakeHF()
            quiet(setup.download_burvision, root, hf, token="tok")
            quiet(setup.download_nara, root, hf, token="tok")
            self.assertEqual([c["repo_id"] for c in hf.snapshots], [setup.HF_BURVISION, setup.HF_NARA])
            self.assertEqual(hf.snapshots[0]["local_dir"], str(root / "models" / "burvision"))
            self.assertEqual(hf.snapshots[1]["local_dir"], str(root / "models" / "nara-mini-v1"))
            self.assertTrue(all(c["token"] == "tok" for c in hf.snapshots))

    def test_download_voxnexus_requests_gguf_and_licence_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hf = FakeHF()
            quiet(setup.download_voxnexus, root, hf, token="tok")
            self.assertEqual([c["filename"] for c in hf.files], list(setup.VOX_FILES))
            self.assertTrue(all(c["repo_id"] == setup.HF_VOXNEXUS for c in hf.files))
            self.assertTrue((root / "models" / "voxnexus-mt" / setup.VOX_GGUF).is_file())
            self.assertTrue((root / "models" / "voxnexus-mt" / "LICENSE").is_file())

    def test_download_voxnexus_gated_error_explains_how_to_get_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            hf = FakeHF(error=GatedRepoError("403"))
            with self.assertRaises(setup.SetupError) as ctx:
                quiet(setup.download_voxnexus, Path(tmp), hf, token=None)
            msg = str(ctx.exception)
            self.assertIn(setup.HF_VOX_URL, msg)
            self.assertIn("accept the license", msg)
            self.assertIn("token", msg.lower())

    def test_is_gated_error(self):
        self.assertTrue(setup._is_gated_error(GatedRepoError("x")))

        class Response:
            status_code = 401

        class HttpError(Exception):
            response = Response()

        self.assertTrue(setup._is_gated_error(HttpError("nope")))
        self.assertFalse(setup._is_gated_error(ValueError("offline")))

    def test_token_from_env(self):
        hf = FakeHF()
        self.assertEqual(setup.ensure_hf_token(hf, env={"HF_TOKEN": " env-token "}, isatty=lambda: False), "env-token")
        self.assertEqual(
            setup.ensure_hf_token(hf, env={"HUGGING_FACE_HUB_TOKEN": "hub"}, isatty=lambda: False), "hub")

    def test_token_from_stored_login(self):
        hf = FakeHF()
        hf.token = "stored"
        asked = []
        token = setup.ensure_hf_token(hf, env={}, getpass_fn=lambda prompt: asked.append(prompt) or "x",
                                      isatty=lambda: True)
        self.assertEqual(token, "stored")
        self.assertEqual(asked, [])

    def test_token_prompt_logs_in_and_skip_returns_none(self):
        hf = FakeHF()
        token, out = quiet(setup.ensure_hf_token, hf, env={}, getpass_fn=lambda prompt: "hf_abc",
                           isatty=lambda: True)
        self.assertEqual(token, "hf_abc")
        self.assertEqual(hf.login_calls, [{"token": "hf_abc", "add_to_git_credential": False}])
        self.assertIn(setup.HF_VOX_URL, out)

        hf2 = FakeHF()
        token, _ = quiet(setup.ensure_hf_token, hf2, env={}, getpass_fn=lambda prompt: "", isatty=lambda: True)
        self.assertIsNone(token)
        self.assertEqual(hf2.login_calls, [])

    def test_no_prompt_when_stdin_is_not_a_tty(self):
        hf = FakeHF()
        self.assertIsNone(setup.ensure_hf_token(hf, env={}, isatty=lambda: False))


class EngineTests(unittest.TestCase):
    def test_cmake_configure_command(self):
        cmd = setup.cmake_configure_command(Path("/src"), Path("/src/build"), "cmake", "/venv/bin/ninja")
        self.assertEqual(cmd[:3], ["cmake", "-S", "/src"])
        self.assertIn("-G", cmd)
        self.assertEqual(cmd[cmd.index("-G") + 1], "Ninja")
        for flag in ("-DCMAKE_BUILD_TYPE=Release", "-DLLAMA_BUILD_TESTS=OFF", "-DLLAMA_BUILD_EXAMPLES=OFF",
                     "-DLLAMA_BUILD_SERVER=OFF", "-DLLAMA_CURL=OFF", "-DCMAKE_MAKE_PROGRAM=/venv/bin/ninja"):
            self.assertIn(flag, cmd)
        plain = setup.cmake_configure_command(Path("/src"), Path("/b"))
        self.assertFalse(any(c.startswith("-DCMAKE_MAKE_PROGRAM=") for c in plain))

    def test_copy_engine_outputs_preserves_symlinks_and_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "build" / "bin"
            src.mkdir(parents=True)
            cli = src / "voxnexus-mt-cli"
            cli.write_text("#!/bin/sh\n", encoding="utf-8")
            cli.chmod(0o755)
            real = src / "libvoxnexus-mt.0.1.3.dylib"
            real.write_bytes(b"vox")
            os.symlink("libvoxnexus-mt.0.1.3.dylib", src / "libvoxnexus-mt.0.dylib")
            os.symlink("libvoxnexus-mt.0.dylib", src / "libvoxnexus-mt.dylib")
            (src / "libllama.1.0.0.dylib").write_bytes(b"llama")
            os.symlink("libllama.1.0.0.dylib", src / "libllama.dylib")
            (src / "libggml.1.0.0.dylib").write_bytes(b"ggml")
            (src / "unrelated.dylib").write_bytes(b"nope")

            dest = tmp / "vendor" / "voxnexus-mt"
            copied = setup.copy_engine_outputs(src, dest)

            out_bin = dest / "bin" / "voxnexus-mt-cli"
            out_lib = dest / "lib"
            self.assertTrue(out_bin.is_file())
            self.assertTrue(out_bin.stat().st_mode & stat.S_IXUSR)
            self.assertTrue((out_lib / "libvoxnexus-mt.0.1.3.dylib").is_file())
            self.assertTrue((out_lib / "libvoxnexus-mt.0.dylib").is_symlink())
            self.assertEqual(os.readlink(out_lib / "libvoxnexus-mt.dylib"), "libvoxnexus-mt.0.dylib")
            self.assertTrue((out_lib / "libllama.dylib").is_symlink())
            self.assertTrue((out_lib / "libggml.1.0.0.dylib").is_file())
            self.assertFalse((out_lib / "unrelated.dylib").exists())
            self.assertIn("bin/voxnexus-mt-cli", copied)
            self.assertIn("lib/libvoxnexus-mt.0.dylib", copied)
            self.assertTrue(setup.engine_ready(tmp))

            # re-copying over an existing install replaces the old entries
            copied2 = setup.copy_engine_outputs(src, dest)
            self.assertEqual(sorted(copied), sorted(copied2))

    def test_copy_engine_outputs_requires_cli_and_libvoxnexus(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "bin"
            src.mkdir()
            with self.assertRaises(setup.SetupError):
                setup.copy_engine_outputs(src, tmp / "dest")
            (src / "voxnexus-mt-cli").write_text("x", encoding="utf-8")
            (src / "libllama.dylib").write_bytes(b"x")
            with self.assertRaises(setup.SetupError) as ctx:
                setup.copy_engine_outputs(src, tmp / "dest")
            self.assertIn("libvoxnexus-mt", str(ctx.exception))

    def test_add_rpath_tolerates_duplicate_but_raises_other_errors(self):
        calls = []

        class Done:
            def __init__(self, code, err=""):
                self.returncode = code
                self.stderr = err

        def runner(cmd, **kwargs):
            calls.append(cmd)
            return Done(0)

        setup.add_rpath(Path("/bin/cli"), runner=runner)
        self.assertEqual(calls[0][0], "install_name_tool")
        self.assertEqual(calls[0][1:3], ["-add_rpath", "@loader_path/../lib"])

        setup.add_rpath(Path("/bin/cli"), runner=lambda cmd, **kw: Done(1, "would duplicate path, file already has LC_RPATH"))
        with self.assertRaises(setup.SetupError):
            quiet(setup.add_rpath, Path("/bin/cli"), runner=lambda cmd, **kw: Done(1, "can't open file"))

    def test_ensure_build_tools_installs_wheels_when_missing(self):
        installed = []
        state = {"found": False}

        def finder(name, extra_dirs=(), which=None):
            return f"/venv/bin/{name}" if state["found"] else None

        def pip_install():
            installed.append(True)
            state["found"] = True

        tools, _ = quiet(setup.ensure_build_tools, Path("/proj"), find=finder, pip_install=pip_install)
        self.assertEqual(tools, {"cmake": "/venv/bin/cmake", "ninja": "/venv/bin/ninja"})
        self.assertEqual(installed, [True])

    def test_ensure_build_tools_uses_existing_tools_without_pip(self):
        tools = setup.ensure_build_tools(Path("/proj"), find=lambda name, extra=(): f"/usr/bin/{name}",
                                         pip_install=lambda: self.fail("pip must not run"))
        self.assertEqual(tools["cmake"], "/usr/bin/cmake")

    def test_ensure_build_tools_raises_when_still_missing(self):
        with self.assertRaises(setup.SetupError) as ctx:
            quiet(setup.ensure_build_tools, Path("/proj"), find=lambda name, extra=(): None, pip_install=lambda: None)
        self.assertIn("cmake", str(ctx.exception))

    def test_find_tool_path_then_extra_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            extra = Path(tmp) / "bin"
            extra.mkdir()
            tool = extra / "cmake"
            tool.write_text("#!/bin/sh\n", encoding="utf-8")
            self.assertEqual(setup.find_tool("cmake", (extra,), which=lambda name: "/usr/bin/" + name),
                             "/usr/bin/cmake")
            self.assertEqual(setup.find_tool("cmake", (extra,), which=lambda name: None), str(tool))
            self.assertIsNone(setup.find_tool("ninja", (extra,), which=lambda name: None))

    def test_build_engine_with_fake_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            commands = []
            rpaths = []

            def runner(cmd, **kwargs):
                commands.append([str(c) for c in cmd])
                if "clone" in cmd:
                    src = Path(cmd[-1])
                    (src / "build" / "bin").mkdir(parents=True)
                    (src / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.14)\n", encoding="utf-8")
                if len(cmd) > 1 and cmd[1] == "--build":
                    out = root / "vendor" / "voxnexus-mt.cpp" / "build" / "bin"
                    out.mkdir(parents=True, exist_ok=True)
                    cli = out / "voxnexus-mt-cli"
                    cli.write_text("#!/bin/sh\n", encoding="utf-8")
                    cli.chmod(0o755)
                    (out / "libvoxnexus-mt.0.1.3.dylib").write_bytes(b"vox")
                    os.symlink("libvoxnexus-mt.0.1.3.dylib", out / "libvoxnexus-mt.dylib")

            orig_tools, orig_rpath = setup.ensure_build_tools, setup.add_rpath
            setup.ensure_build_tools = lambda root: {"cmake": "cmake", "ninja": "ninja"}
            setup.add_rpath = lambda binary, *a, **kw: rpaths.append(Path(binary))
            try:
                quiet(setup.build_engine, root, git="git", runner=runner)
            finally:
                setup.ensure_build_tools, setup.add_rpath = orig_tools, orig_rpath

            self.assertIn("clone", commands[0])
            self.assertIn(setup.ENGINE_REPO, commands[0])
            self.assertIn(setup.ENGINE_TAG, commands[0])
            self.assertEqual(commands[1][0], "cmake")
            self.assertIn("-G", commands[1])
            self.assertEqual(commands[2][:3], ["cmake", "--build", str(root / "vendor" / "voxnexus-mt.cpp" / "build")])
            self.assertIn("voxnexus-mt-cli", commands[2])
            self.assertTrue(setup.engine_ready(root))
            self.assertEqual(rpaths, [root / "vendor" / "voxnexus-mt" / "bin" / "voxnexus-mt-cli"])

    def test_build_engine_reuses_existing_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "vendor" / "voxnexus-mt.cpp"
            src.mkdir(parents=True)
            (src / "CMakeLists.txt").write_text("x", encoding="utf-8")
            commands = []

            def runner(cmd, **kwargs):
                commands.append([str(c) for c in cmd])
                if len(cmd) > 1 and cmd[1] == "--build":
                    out = src / "build" / "bin"
                    out.mkdir(parents=True, exist_ok=True)
                    (out / "voxnexus-mt-cli").write_text("x", encoding="utf-8")
                    (out / "libvoxnexus-mt.dylib").write_bytes(b"vox")

            orig_tools, orig_rpath = setup.ensure_build_tools, setup.add_rpath
            setup.ensure_build_tools = lambda root: {"cmake": "cmake", "ninja": "ninja"}
            setup.add_rpath = lambda binary, *a, **kw: None
            try:
                quiet(setup.build_engine, root, runner=runner)
            finally:
                setup.ensure_build_tools, setup.add_rpath = orig_tools, orig_rpath
            self.assertFalse(any("clone" in c for c in commands))
            self.assertEqual(len(commands), 2)


class ChecksumTests(unittest.TestCase):
    def test_read_sha256sums(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SHA256SUMS"
            good = "a" * 64
            path.write_text(f"{good}  {setup.VOX_GGUF}\n\n{good} *other.bin\n", encoding="utf-8")
            self.assertEqual(setup.read_sha256sums(path), {setup.VOX_GGUF: good, "other.bin": good})
            self.assertEqual(setup.read_sha256sums(Path(tmp) / "missing"), {})

    def test_verify_gguf_checksum_ok_mismatch_and_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = root / "models" / "voxnexus-mt"
            d.mkdir(parents=True)
            payload = b"fake weights"
            (d / setup.VOX_GGUF).write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            (d / "SHA256SUMS").write_text(f"{digest}  {setup.VOX_GGUF}\n", encoding="utf-8")
            self.assertEqual(setup.verify_gguf_checksum(root), (True, "sha256 OK"))

            (d / "SHA256SUMS").write_text(f"{'0' * 64}  {setup.VOX_GGUF}\n", encoding="utf-8")
            ok, detail = setup.verify_gguf_checksum(root)
            self.assertFalse(ok)
            self.assertIn("mismatch", detail)

            (d / "SHA256SUMS").unlink()
            self.assertEqual(setup.verify_gguf_checksum(root), (True, "no SHA256SUMS entry (skipped)"))


class FullSetupTests(unittest.TestCase):
    def test_full_setup_downloads_only_the_missing_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root, vox=False)
            hf = FakeHF()
            orig = (setup.ensure_hf, setup.ensure_hf_token)
            setup.ensure_hf = lambda: hf
            setup.ensure_hf_token = lambda hf, **kw: "tok"
            try:
                code, out = quiet(setup.full_setup, root, preflight=lambda: True, skip_verify=True)
            finally:
                setup.ensure_hf, setup.ensure_hf_token = orig
            self.assertTrue(code)
            self.assertEqual([c["filename"] for c in hf.files], list(setup.VOX_FILES))
            self.assertEqual(hf.snapshots, [])
            self.assertIn("already present", out)
            self.assertIn("skipped (--skip-verify)", out)
            self.assertIn("mysub", out)

    def test_full_setup_fails_when_screen_recording_is_denied(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            orig = setup.request_screen_recording
            asked = []
            setup.request_screen_recording = lambda: asked.append(True) or False
            try:
                code, out = quiet(setup.full_setup, root, preflight=lambda: False, skip_verify=True)
            finally:
                setup.request_screen_recording = orig
            self.assertFalse(code)
            self.assertEqual(asked, [True])
            self.assertIn("Screen Recording", out)
            self.assertIn("Privacy & Security", out)

    def test_full_setup_requires_the_project_venv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            orig = setup.in_venv
            setup.in_venv = lambda: False
            try:
                with self.assertRaises(setup.SetupError) as ctx:
                    quiet(setup.full_setup, root, preflight=lambda: True, skip_verify=True)
            finally:
                setup.in_venv = orig
            self.assertIn("venv", str(ctx.exception))

    def test_main_reports_setup_error_as_exit_code_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_project(root)
            orig = setup.in_venv
            setup.in_venv = lambda: False
            try:
                code, err = quiet(setup.main, ["--root", str(root)], preflight=lambda: True)
            finally:
                setup.in_venv = orig
            self.assertEqual(code, 1)
            self.assertIn("virtualenv", err)


if __name__ == "__main__":
    unittest.main()
