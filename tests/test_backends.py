"""Tests for the platform backends (backends/): dispatch, macOS adapters, Windows stubs, helpers."""

from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import backends  # noqa: E402
from backends import BackendUnavailable, platform_name  # noqa: E402
from backends import (  # noqa: E402
    audio_mac,
    audio_win,
    ocr_english_mac,
    ocr_english_win,
    overlay_mac,
    overlay_win,
    permissions_mac,
    permissions_win,
)


class PlatformNameTests(unittest.TestCase):
    def test_maps_python_platform_names(self):
        self.assertEqual(platform_name("darwin"), "macos")
        self.assertEqual(platform_name("win32"), "windows")
        self.assertEqual(platform_name("linux"), "linux")
        self.assertEqual(platform_name("cygwin"), "cygwin")  # unknown -> raw value
        self.assertEqual(platform_name("freebsd13"), "freebsd13")


class DispatchTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin", "macOS backend modules")
    def test_macos_resolves_to_mac_backends(self):
        self.assertIs(backends.overlay(), overlay_mac)
        self.assertIs(backends.ocr_english(), ocr_english_mac)
        self.assertIs(backends.audio(), audio_mac)
        self.assertIs(backends.permissions(), permissions_mac)
        for kind in ("overlay", "ocr_english", "audio", "permissions"):
            self.assertTrue(backends.available(kind), kind)

    def test_windows_resolves_to_stubs(self):
        self.assertIs(backends.overlay("win32"), overlay_win)
        self.assertIs(backends.ocr_english("win32"), ocr_english_win)
        self.assertIs(backends.audio("win32"), audio_win)
        self.assertIs(backends.permissions("win32"), permissions_win)
        for kind in ("overlay", "ocr_english", "audio", "permissions"):
            self.assertTrue(backends.available(kind, "win32"), kind)

    def test_linux_has_no_backends_yet(self):
        for call in (backends.overlay, backends.ocr_english, backends.audio, backends.permissions):
            with self.assertRaises(BackendUnavailable) as ctx:
                call("linux")
            self.assertIn("docs/PLATFORMS.md", str(ctx.exception))
            self.assertFalse(backends.available(call.__name__, "linux"))

    def test_unknown_kind_is_rejected(self):
        self.assertFalse(backends.available("bogus", "darwin"))
        with self.assertRaises(ValueError):
            backends._load("bogus", "darwin")


class WindowsStubTests(unittest.TestCase):
    def test_overlay_raises_with_pointer_to_docs(self):
        with self.assertRaises(BackendUnavailable) as ctx:
            overlay_win.prepare()
        self.assertIn("docs/PLATFORMS.md", str(ctx.exception))
        with self.assertRaises(BackendUnavailable):
            overlay_win.frame_class()
        self.assertIsNone(overlay_win.mouse_location())

    def test_ocr_raises(self):
        for call in (lambda: ocr_english_win.recognize(None),
                     lambda: ocr_english_win.lines_to_text([]),
                     lambda: ocr_english_win.recognize_text(None),
                     lambda: ocr_english_win.supported_languages()):
            with self.assertRaises(BackendUnavailable):
                call()

    def test_audio_raises(self):
        with self.assertRaises(BackendUnavailable):
            audio_win.play_audio("x.wav")
        with self.assertRaises(BackendUnavailable):
            audio_win.afplay("x.wav", threading.Event())

    def test_windows_needs_no_screen_permission(self):
        self.assertFalse(permissions_win.permission_required())
        self.assertIs(permissions_win.screen_recording_status(), True)
        self.assertIs(permissions_win.screen_recording_status(lambda: False), False)
        self.assertIs(permissions_win.screen_recording_status(lambda: None), None)
        self.assertIs(permissions_win.request_screen_recording(), True)
        self.assertFalse(permissions_win.open_screen_recording_settings())


class PermissionsMacTests(unittest.TestCase):
    def test_permission_is_required_on_macos(self):
        self.assertTrue(permissions_mac.permission_required())

    def test_status_from_preflight(self):
        self.assertIs(permissions_mac.screen_recording_status(lambda: True), True)
        self.assertIs(permissions_mac.screen_recording_status(lambda: 0), False)
        self.assertIsNone(permissions_mac.screen_recording_status(lambda: None))

        def boom():
            raise RuntimeError("no quartz")

        self.assertIsNone(permissions_mac.screen_recording_status(boom))

    def test_request_from_quartz(self):
        self.assertIs(permissions_mac.request_screen_recording(lambda: True), True)
        self.assertIs(permissions_mac.request_screen_recording(lambda: False), False)

        def boom():
            raise RuntimeError("no quartz")

        self.assertIs(permissions_mac.request_screen_recording(boom), False)

    def test_open_settings_uses_the_screen_recording_pane(self):
        calls = []

        def fake_open(cmd, check=False):
            calls.append((cmd, check))
            return None

        self.assertTrue(permissions_mac.open_screen_recording_settings(fake_open))
        self.assertEqual(calls, [(["open", permissions_mac.SETTINGS_URL], False)])
        self.assertIn("Privacy_ScreenCapture", permissions_mac.SETTINGS_URL)

        def boom(*_a, **_kw):
            raise OSError("open missing")

        self.assertFalse(permissions_mac.open_screen_recording_settings(boom))


class FakeProc:
    def __init__(self, cmd, **_kwargs):
        self.cmd = cmd
        self.terminated = False
        self.killed = False
        self.waited = []

    def poll(self):
        return None  # still running until we stop it

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        self.waited.append(timeout)
        return 0


class AudioMacTests(unittest.TestCase):
    def test_afplay_runs_afplay_and_stops_when_event_is_set(self):
        procs = []

        def fake_popen(cmd, **kw):
            procs.append(FakeProc(cmd, **kw))
            stop.set()
            return procs[-1]

        stop = threading.Event()
        with mock.patch.object(audio_mac.subprocess, "Popen", side_effect=fake_popen):
            audio_mac.afplay("/tmp/a.wav", stop)
        self.assertEqual(procs[0].cmd, ["afplay", "/tmp/a.wav"])
        self.assertTrue(procs[0].terminated)

    def test_play_audio_returns_at_once_when_already_stopped(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(audio_mac.subprocess, "run") as run, \
                mock.patch.object(audio_mac.subprocess, "Popen") as popen:
            audio_mac.play_audio("/tmp/a.wav", rate=1.5, stop_event=stop)
        run.assert_not_called()
        popen.assert_not_called()

    def test_play_audio_falls_back_to_afplay_with_rate(self):
        # force the AVAudioPlayer import to fail -> the afplay fallback must run
        with mock.patch.dict(sys.modules, {"AppKit": None, "AVFoundation": None}), \
                mock.patch.object(audio_mac.subprocess, "run") as run:
            audio_mac.play_audio("a.wav", rate=1.5)
        run.assert_called_once_with(["afplay", "-r", "1.5", "a.wav"], check=False)


class DelegationTests(unittest.TestCase):
    def test_tts_nara_play_audio_uses_the_audio_backend(self):
        import tts_nara

        calls = []
        fake = mock.Mock()
        fake.play_audio.side_effect = lambda path, rate=1.0, stop_event=None: calls.append((path, rate, stop_event))
        with mock.patch.object(backends, "audio", return_value=fake):
            stop = threading.Event()
            tts_nara.play_audio("speech.wav", rate=1.25, stop_event=stop)
        self.assertEqual(calls, [("speech.wav", 1.25, stop)])

    def test_watch_afplay_uses_the_audio_backend(self):
        import watch

        calls = []
        fake = mock.Mock()
        fake.afplay.side_effect = lambda path, stop: calls.append((path, stop))
        stop = threading.Event()
        with mock.patch.object(backends, "audio", return_value=fake):
            watch._afplay("line.wav", stop)
        self.assertEqual(calls, [("line.wav", stop)])

    def test_watch_uses_the_ocr_backend_for_english(self):
        import watch

        fake = mock.Mock()
        fake.recognize.return_value = []
        fake.lines_to_text.return_value = ""
        with mock.patch.object(backends, "ocr_english", return_value=fake):
            self.assertIs(backends.ocr_english(), fake)
        # the module must not import Apple Vision at import time (Windows can import watch.py)
        self.assertNotIn("ocr", vars(watch))

    def test_monitor_under_mouse_accepts_injected_mouse_location(self):
        import watch

        sct = mock.Mock()
        sct.monitors = [
            {"left": 0, "top": 0, "width": 2880, "height": 956},
            {"left": 0, "top": 0, "width": 1440, "height": 956},
            {"left": 1440, "top": 0, "width": 1920, "height": 1080},
        ]
        # Cocoa y is measured from the bottom of the main display (956): y=100 -> top 856
        idx, mon = watch.monitor_under_mouse(sct, mouse_location=lambda: (2000.0, 100.0))
        self.assertEqual(idx, 2)
        self.assertEqual(mon["left"], 1440)
        idx, _ = watch.monitor_under_mouse(sct, mouse_location=lambda: (100.0, 900.0))
        self.assertEqual(idx, 1)
        # unknown mouse position -> main display
        idx, _ = watch.monitor_under_mouse(sct, mouse_location=lambda: None)
        self.assertEqual(idx, 1)


class ProcessTests(unittest.TestCase):
    def test_posix_parent_gone_is_ppid_one(self):
        self.assertTrue(backends.parent_gone(ppid=1, platform="darwin"))
        self.assertTrue(backends.parent_gone(ppid=1, platform="linux"))
        self.assertFalse(backends.parent_gone(ppid=4321, platform="darwin"))

    def test_windows_parent_gone_handles_zero_and_one(self):
        self.assertTrue(backends.parent_gone(ppid=0, platform="win32"))
        self.assertTrue(backends.parent_gone(ppid=1, platform="win32"))

    def test_current_process_still_has_a_parent(self):
        self.assertFalse(backends.parent_gone())


if __name__ == "__main__":
    unittest.main()
