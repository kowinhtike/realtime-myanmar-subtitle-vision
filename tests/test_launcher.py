"""Tests for launcher.py — local panel server, single-instance lock, /api/quit, headless mode."""

from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import launcher  # noqa: E402

FAKE_WATCHER = r'''
import sys, threading, time
def control():
    for raw in sys.stdin:
        cmd = raw.strip().lower()
        if cmd == "read on":
            print("  [gate] reading on", flush=True)
        elif cmd == "read off":
            print("  [gate] reading paused", flush=True)
threading.Thread(target=control, daemon=True).start()
print("watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision", flush=True)
time.sleep(30)
'''


def wait_for(predicate, timeout=6.0, step=0.05):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(step)
    return predicate()


def http_json(url: str, method: str = "GET", body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=3) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class LockTests(unittest.TestCase):
    def test_second_lock_fails_until_the_first_is_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = launcher.acquire_lock(tmp)
            self.assertIsNotNone(first)
            try:
                self.assertIsNone(launcher.acquire_lock(tmp))
            finally:
                first.close()
            second = launcher.acquire_lock(tmp)
            self.assertIsNotNone(second)
            second.close()

    def test_instance_url_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(launcher.read_instance_url(tmp))
            launcher.write_instance_url(tmp, "http://127.0.0.1:8765/")
            self.assertEqual(launcher.read_instance_url(tmp), "http://127.0.0.1:8765/")
            # clearing with a different url keeps it
            launcher.clear_instance_url(tmp, "http://127.0.0.1:9999/")
            self.assertEqual(launcher.read_instance_url(tmp), "http://127.0.0.1:8765/")
            launcher.clear_instance_url(tmp, "http://127.0.0.1:8765/")
            self.assertIsNone(launcher.read_instance_url(tmp))

    def test_lock_creates_the_data_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "data"
            handle = launcher.acquire_lock(target)
            self.assertIsNotNone(handle)
            handle.close()
            self.assertTrue((target / launcher.LOCK_NAME).is_file())


class ExternalLinkTests(unittest.TestCase):
    """Links in the app window: local panel URLs stay inside, everything else opens in the browser."""

    def test_local_urls_stay_in_the_app_window(self):
        for url in ("http://127.0.0.1:8765/", "http://127.0.0.1:8766/api/state", "http://localhost:8765/",
                    "https://127.0.0.1:8765/x", "http://[::1]:8765/"):
            self.assertTrue(launcher.is_local_url(url), url)
            self.assertIsNone(launcher.external_url(url), url)

    def test_external_links_go_to_the_browser(self):
        for url in ("https://donate-win.netlify.app/",
                    "https://github.com/kowinhtike/realtime-myanmar-subtitle-vision",
                    "http://example.com/page?x=1", "mailto:iamwinhtike@gmail.com"):
            self.assertFalse(launcher.is_local_url(url), url)
            self.assertEqual(launcher.external_url(url), url)

    def test_in_page_and_unknown_urls_are_not_external(self):
        for url in ("about:blank", "data:text/html,hi", "file:///etc/passwd", "", "javascript:void(0)"):
            self.assertIsNone(launcher.external_url(url), url)
        self.assertIsNone(launcher.external_url("https://not a url"))

    def test_custom_local_hosts(self):
        self.assertFalse(launcher.is_local_url("http://127.0.0.1:8765/", hosts=("panel.local",)))
        self.assertEqual(launcher.external_url("http://panel.local:8765/", hosts=("panel.local",)), None)

    def test_open_external_uses_the_opener_and_handles_errors(self):
        self.assertTrue(launcher.open_external("https://donate-win.netlify.app/", opener=lambda u: True))
        calls = []
        self.assertTrue(launcher.open_external("https://example.com/", opener=lambda u: calls.append(u) or True))
        self.assertEqual(calls, ["https://example.com/"])

        def boom(_url):
            raise RuntimeError("no browser")

        self.assertFalse(launcher.open_external("https://example.com/", opener=boom))


class LauncherServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.settings = self.tmpdir / "radio.json"
        self.settings.write_text(json.dumps({"speed": 1.3, "fps": 4, "idle": True, "ocr": "burmese",
                                             "translate": True}), encoding="utf-8")
        self.launcher = launcher.Launcher(port=19100, settings_path=self.settings,
                                          log_path=self.tmpdir / "frame.log")
        self.url = self.launcher.start()

    def tearDown(self):
        self.launcher.shutdown()
        self.tmp.cleanup()

    def test_serves_the_panel_and_state(self):
        self.assertTrue(self.url.startswith("http://127.0.0.1:"))
        status, state = http_json(self.url + "api/state")
        self.assertEqual(status, 200)
        self.assertFalse(state["running"])
        self.assertEqual(state["settings"]["ocr"], "burmese")
        with urllib.request.urlopen(self.url, timeout=3) as resp:
            html = resp.read().decode("utf-8")
        self.assertIn("<html", html.lower())

    def test_quit_without_desktop_callback_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            http_json(self.url + "api/quit", method="POST", body={})
        self.assertEqual(ctx.exception.code, 409)
        ctx.exception.close()

    def test_quit_calls_the_desktop_callback(self):
        called = threading.Event()
        self.launcher.panel.quit_callback = called.set
        status, body = http_json(self.url + "api/quit", method="POST", body={})
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertTrue(called.wait(3), "quit callback was not called")

    def test_start_uses_the_next_free_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(1)
            busy = sock.getsockname()[1]
            other = launcher.Launcher(port=busy, settings_path=self.settings,
                                      log_path=self.tmpdir / "frame2.log")
            try:
                url = other.start()
                self.assertNotEqual(url, f"http://127.0.0.1:{busy}/")
                self.assertIn("127.0.0.1", url)
            finally:
                other.shutdown()

    def test_shutdown_is_idempotent(self):
        self.launcher.shutdown()
        self.launcher.shutdown()
        self.assertIsNone(self.launcher.server)

    def test_panel_start_stop_through_the_launcher(self):
        fake_watch = self.tmpdir / "fake_watch.py"
        fake_watch.write_text(FAKE_WATCHER, encoding="utf-8")
        self.launcher.panel.build_args = lambda start_paused=None: [sys.executable, "-u", str(fake_watch)]
        self.launcher.panel.start()
        self.assertTrue(wait_for(lambda: http_json(self.url + "api/state")[1]["running"]))
        self.launcher.panel.stop()
        self.assertTrue(wait_for(lambda: not http_json(self.url + "api/state")[1]["running"]))
        self.assertFalse(self.launcher.panel.snapshot()["running"])


class HeadlessProcessTests(unittest.TestCase):
    """launcher.py --no-open: serves the panel, second launch sees the lock, SIGTERM stops it."""

    def _free_port(self) -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def test_single_instance_and_clean_sigterm(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            env = dict(os.environ)
            env["RMSV_DATA_DIR"] = str(tmpdir)
            env["RMSV_LOG_DIR"] = str(tmpdir)
            port = self._free_port()
            proc = subprocess.Popen(
                [sys.executable, "-u", str(ROOT / "launcher.py"), "--no-open", "--port", str(port)],
                env=env, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            try:
                url = f"http://127.0.0.1:{port}/"
                self.assertTrue(wait_for(lambda: self._up(url), timeout=8),
                                "launcher did not start serving")
                self.assertTrue((tmpdir / launcher.URL_NAME).is_file())

                # a second launch must notice the lock, report the running URL and exit 0
                second = subprocess.run(
                    [sys.executable, str(ROOT / "launcher.py"), "--no-open", "--port", str(port + 1)],
                    env=env, cwd=str(ROOT), capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(second.returncode, 0)
                self.assertIn("already running", second.stdout)
                self.assertIn(url, second.stdout)

                proc.send_signal(signal.SIGTERM)
                self.assertEqual(proc.wait(timeout=8), 0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                if proc.stdout is not None:
                    proc.stdout.close()
            self.assertFalse((tmpdir / launcher.URL_NAME).exists())

    @staticmethod
    def _up(url: str) -> bool:
        try:
            with urllib.request.urlopen(url + "api/state", timeout=1) as resp:
                return resp.status == 200
        except Exception:
            return False


if __name__ == "__main__":
    unittest.main()
