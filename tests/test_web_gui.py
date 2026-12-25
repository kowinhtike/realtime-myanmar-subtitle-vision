"""Tests for the web control panel (web_gui.py): controller lifecycle + HTTP API.

No models are loaded: the watcher child is replaced by a tiny script that prints the
watcher stdout protocol and sleeps until it is terminated.
"""
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import panel_core  # noqa: E402
import web_gui  # noqa: E402

FAKE_WATCHER = r'''
import sys, threading, time
def control():
    for raw in sys.stdin:
        cmd = raw.strip().lower()
        if cmd == "read on":
            print("  [gate] reading on", flush=True)
        elif cmd == "read off":
            print("  [gate] reading paused", flush=True)
        elif cmd == "reset":
            print("  [reset] old text cleared (queued 0, speaking 0)", flush=True)
        elif cmd.startswith("style "):
            print("  [style] subtitle style " + cmd[6:], flush=True)
        elif cmd.startswith("color "):
            print("  [color] subtitle colour " + cmd[6:], flush=True)
        elif cmd == "pick":
            print("  [color] subtitle colour #ffe600", flush=True)
threading.Thread(target=control, daemon=True).start()
print("watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision", flush=True)
print("translate: English -> Burmese at TTS with VoxNexus-MT (fake)", flush=True)
print("[12:00:00] Hello there", flush=True)
print("  -> tank: Hello there  (queue 1)", flush=True)
print("  [my] ဟယ်လို", flush=True)
print("  .. synth: ဟယ်လို  (tank 0)", flush=True)
print("  >> speak: ဟယ်လို", flush=True)
print('  [tank] {"pending": "", "stable": 0, "queue": ["next line"], "spoken": ["Hello there"], "dropped": 0, "synth": "", "play": ""}', flush=True)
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


class _PanelCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name)
        self.settings_path = self.tmpdir / "radio.json"
        self.settings_path.write_text(
            json.dumps({"speed": 1.3, "fps": 4, "idle": True, "ocr": "english", "translate": True}),
            encoding="utf-8",
        )
        self.fake_watch = self.tmpdir / "fake_watch.py"
        self.fake_watch.write_text(FAKE_WATCHER, encoding="utf-8")
        self.panel = web_gui.WebPanel(settings_path=self.settings_path, log_path=self.tmpdir / "frame.log")

    def tearDown(self):
        self.panel.shutdown()
        self.tmp.cleanup()


class PanelControllerTests(_PanelCase):
    def test_build_args_uses_shared_panel_core(self):
        args = self.panel.build_args()
        self.assertEqual(args[args.index("--engine") + 1], "vision")
        self.assertEqual(args[args.index("--lang") + 1], "en-US")
        self.assertIn("--translate", args)
        self.assertEqual(args[args.index("--speed") + 1], "1.30")
        self.assertEqual(args[args.index("--interval") + 1], "0.250")
        self.assertNotIn("--tail-frames", args)  # removed with Auto mode
        self.assertEqual(args[args.index("--style") + 1], "line")  # default subtitle style
        # START press: the watcher starts paused; READ toggle switches reading on (no countdown)
        self.assertIn("--start-paused", args)
        self.assertNotIn("--start-delay", args)
        self.assertNotIn("--start-paused", panel_core.build_args(self.panel.settings, start_paused=False))

    def test_start_press_is_paused_and_restarts_keep_read_state(self):
        seen = []

        def fake_args(start_paused=None):
            seen.append(start_paused)
            return [sys.executable, "-u", str(self.fake_watch)]

        self.panel.build_args = fake_args
        self.panel.start()  # like pressing Start in the web GUI -> paused until READ is on
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertFalse(self.panel.snapshot()["read"])
        self.panel.set_read(True)  # switch READ on
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["read"]))
        self.panel.update_settings({"fps": 2})  # restart on a settings change -> keeps reading on
        self.assertTrue(wait_for(lambda: len(seen) >= 2))
        self.panel.stop()
        self.assertIs(seen[0], True)  # True -> --start-paused
        self.assertIs(seen[1], False)  # was reading -> restart reads immediately
        self.assertFalse(self.panel.snapshot()["read"])

    def test_read_toggle_pauses_and_resumes_reading(self):
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertFalse(self.panel.snapshot()["read"])

        self.panel.set_read(True)
        snap = wait_for(lambda: (lambda s: s if s["read"] and
                                 any("[gate] reading on" in line for line in s["log"]) else None)(
            self.panel.snapshot()))
        self.assertIsNotNone(snap, "gate reading on was not parsed")
        self.assertTrue(snap["status"].startswith("ON AIR"))

        self.panel.set_read(False)
        snap = wait_for(lambda: (lambda s: s if not s["read"] and
                                 any("[gate] reading paused" in line for line in s["log"]) else None)(
            self.panel.snapshot()))
        self.assertEqual(snap["status"], "PAUSED — READ is off")

        self.panel.stop()
        with self.assertRaises(RuntimeError):
            self.panel.set_read(True)  # not running any more

    def test_start_feeds_state_from_watcher_stdout_and_stop_resets(self):
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.panel.start()
        snap = wait_for(lambda: (lambda s: s if s["translated"] != "—" and s["tank"] else None)(self.panel.snapshot()))
        self.assertIsNotNone(snap, "fake watcher output was not parsed in time")
        self.assertTrue(snap["running"])
        self.assertEqual(snap["status"], "ON AIR — speaking")
        self.assertEqual(snap["tone"], "ok")
        self.assertEqual(snap["speak"], "ဟယ်လို")
        self.assertEqual(snap["heard"], "Hello there")
        self.assertEqual(snap["translated"], "ဟယ်လို")
        self.assertEqual(snap["tank"]["queue"], ["next line"])
        self.assertTrue(any("-> tank: Hello there" in line for line in snap["log"]))
        self.assertIn("x=1 y=2 w=300 h=100", snap["hint"])

        self.panel.stop()
        snap = self.panel.snapshot()
        self.assertFalse(snap["running"])
        self.assertEqual(snap["status"], "OFF AIR")
        self.assertEqual(snap["tank"], {})
        self.assertEqual(snap["translated"], "—")

    def test_update_settings_validates_and_persists(self):
        self.panel.update_settings({"ocr": "burmese"})
        self.assertEqual(self.panel.settings["ocr"], "burmese")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["ocr"], "burmese")
        self.assertNotIn("--translate", self.panel.build_args())
        with self.assertRaises(ValueError):
            self.panel.update_settings({"ocr": "klingon"})
        with self.assertRaises(ValueError):
            self.panel.update_settings({"speed": 99})
        with self.assertRaises(ValueError):
            self.panel.update_settings({"fps": "fast"})
        self.assertEqual(self.panel.settings["ocr"], "burmese")  # bad patch changed nothing
        self.panel.update_settings({"fps": 1})  # slow OCR rate for word-by-word captions
        self.assertEqual(self.panel.settings["fps"], 1)
        self.assertIn("--interval", self.panel.build_args())
        self.assertIn("1.000", self.panel.build_args())

    def test_read_as_is_fixed_to_burmese(self):
        # READ AS is hidden from the UI and fixed to Burmese: a stale "translate": false is ignored
        self.settings_path.write_text(
            json.dumps({"speed": 1.3, "fps": 4, "idle": True, "ocr": "english", "translate": False}),
            encoding="utf-8",
        )
        loaded = panel_core.load_settings(self.settings_path)
        self.assertTrue(loaded["translate"])
        self.assertIn("--translate", panel_core.build_args(loaded))
        self.assertTrue(self.panel.settings["translate"])
        self.assertIn("--translate", self.panel.build_args())
        with self.assertRaises(ValueError):
            self.panel.update_settings({"translate": False})
        self.assertTrue(self.panel.settings["translate"])
        self.assertIn("--translate", self.panel.build_args())

    def test_setting_change_restarts_running_watcher(self):
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        first = self.panel.proc
        self.panel.update_settings({"fps": 2})
        # the restart is synchronous: the old watcher is gone and a new one is already running
        self.assertIsNotNone(self.panel.proc)
        self.assertIsNot(self.panel.proc, first)
        self.assertIsNotNone(first.poll())  # old watcher was terminated
        self.assertIsNone(self.panel.proc.poll())
        snap = self.panel.snapshot()
        self.assertTrue(snap["running"])
        self.assertEqual(snap["settings"]["fps"], 2)

    def test_stop_and_start_are_serialised(self):
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        # concurrent toggles must not leave an orphan watcher behind
        threads = [threading.Thread(target=self.panel.toggle) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=6)
        snap = self.panel.snapshot()
        if snap["running"]:
            self.panel.stop()
        self.assertFalse(self.panel.snapshot()["running"])
        self.assertEqual(self.panel.snapshot()["status"], "OFF AIR")
        # no orphaned fake watcher left behind
        left = subprocess.run(["pgrep", "-f", str(self.fake_watch)], capture_output=True, text=True)
        self.assertEqual(left.stdout.strip(), "", f"orphan watcher processes: {left.stdout}")

    def test_floating_ocr_switch_saves_and_restarts_with_other_engine(self):
        # Simulates the OCR row on the floating container: the watcher prints "[ocr] engine english";
        # the panel must save radio.json and restart the watcher with Apple Vision (keeping READ on).
        self.panel.update_settings({"ocr": "burmese"})  # not running -> just saves
        ocr_watch = self.tmpdir / "fake_ocr_watch.py"
        ocr_watch.write_text(
            "import sys, threading, time\n"
            "def control():\n"
            "    for raw in sys.stdin:\n"
            "        cmd = raw.strip().lower()\n"
            "        if cmd == 'ocr english':\n"
            "            print('  [ocr] engine english', flush=True)\n"
            "        elif cmd == 'ocr burmese':\n"
            "            print('  [ocr] engine burmese', flush=True)\n"
            "print('watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision', flush=True)\n"
            "threading.Thread(target=control, daemon=True).start()\n"
            "time.sleep(30)\n",
            encoding="utf-8",
        )
        seen = []

        def fake_args(start_paused=None):
            seen.append(panel_core.build_args(self.panel.settings, start_paused=start_paused))
            return [sys.executable, "-u", str(ocr_watch)]

        self.panel.build_args = fake_args
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertTrue(wait_for(lambda: any("watching:" in l for l in self.panel.snapshot()["log"])))
        self.panel.set_read(True)  # reading on -> the OCR switch must keep it
        first = self.panel.proc
        first.stdin.write("ocr english\n")
        first.stdin.flush()
        self.assertTrue(wait_for(lambda: len(seen) >= 2 and self.panel.settings["ocr"] == "english"))
        self.assertIsNot(first, self.panel.proc)
        self.assertEqual(seen[0][seen[0].index("--engine") + 1], "burmese")
        self.assertEqual(seen[1][seen[1].index("--engine") + 1], "vision")
        self.assertEqual(seen[1][seen[1].index("--lang") + 1], "en-US")
        self.assertIn("--translate", seen[1])
        self.assertNotIn("--start-paused", seen[1])  # READ stayed on across the engine switch
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["ocr"], "english")
        time.sleep(0.4)
        self.assertEqual(len(seen), 2)  # converges: no restart loop
        self.assertTrue(self.panel.snapshot()["running"])
        self.panel.stop()

    def test_ocr_mode_matching_settings_does_not_restart(self):
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        first = self.panel.proc
        self.panel._apply_ocr_mode("english")  # radio.json already says english -> nothing to do
        self.assertIs(self.panel.proc, first)
        self.panel.stop()

    # ---- subtitle style (line | stream): live switch, no restart ------------------
    def test_style_setting_saved_and_passed_to_watcher(self):
        args = self.panel.build_args()
        self.assertEqual(args[args.index("--style") + 1], "line")  # default when radio.json has none
        self.panel.update_settings({"style": "stream"})  # not running -> just saves
        self.assertEqual(self.panel.settings["style"], "stream")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["style"], "stream")
        self.assertEqual(self.panel.build_args()[self.panel.build_args().index("--style") + 1], "stream")
        with self.assertRaises(ValueError):
            self.panel.update_settings({"style": "klingon"})
        with self.assertRaises(ValueError):
            self.panel.update_settings({"style": "auto"})  # removed style is rejected
        self.assertEqual(self.panel.settings["style"], "stream")  # bad patch changed nothing

    def test_style_switch_is_live_without_restart(self):
        seen = []

        def fake_args(start_paused=None):
            seen.append(start_paused)
            return [sys.executable, "-u", str(self.fake_watch)]

        self.panel.build_args = fake_args
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertTrue(wait_for(lambda: any("watching:" in l for l in self.panel.snapshot()["log"])))
        self.panel.set_read(True)
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["read"]))
        first = self.panel.proc
        self.panel.update_settings({"style": "stream"})  # default is Line -> switch to Phrase
        # no restart: same watcher process, same start count, READ stays on
        self.assertIs(self.panel.proc, first)
        self.assertEqual(len(seen), 1)
        self.assertEqual(self.panel.settings["style"], "stream")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["style"], "stream")
        self.assertTrue(self.panel.snapshot()["read"])
        # the watcher echoed "[style] subtitle style stream" and the state follows it
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["style"] == "stream"))
        self.assertTrue(wait_for(lambda: any("[style] subtitle style stream" in l
                                             for l in self.panel.snapshot()["log"])))
        self.assertIs(self.panel.proc, first)
        self.panel.stop()

    def test_floating_style_row_saves_without_restart(self):
        # Simulates the STYLE row on the floating container: the watcher prints
        # "[style] subtitle style stream"; the panel saves radio.json and keeps the same process.
        style_watch = self.tmpdir / "fake_style_watch.py"
        style_watch.write_text(
            "import sys, threading, time\n"
            "def control():\n"
            "    for raw in sys.stdin:\n"
            "        cmd = raw.strip().lower()\n"
            "        if cmd.startswith('style '):\n"
            "            print('  [style] subtitle style ' + cmd[6:], flush=True)\n"
            "print('watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision', flush=True)\n"
            "print('  [style] subtitle style line', flush=True)\n"
            "threading.Thread(target=control, daemon=True).start()\n"
            "time.sleep(30)\n",
            encoding="utf-8",
        )
        seen = []

        def fake_args(start_paused=None):
            seen.append(start_paused)
            return [sys.executable, "-u", str(style_watch)]

        self.panel.build_args = fake_args
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["style"] == "line"))
        first = self.panel.proc
        first.stdin.write("style stream\n")  # what the pill does when Phrase is clicked
        first.stdin.flush()
        self.assertTrue(wait_for(lambda: self.panel.settings["style"] == "stream"))
        self.assertIs(self.panel.proc, first)  # live: never restarted
        self.assertEqual(len(seen), 1)
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["style"], "stream")
        time.sleep(0.4)
        self.assertEqual(len(seen), 1)  # converges: no restart / no loop
        self.assertEqual(self.panel.snapshot()["style"], "stream")
        self.panel.stop()

    # ---- subtitle colour (auto | white | yellow | #rrggbb): live switch, eyedropper -------
    def test_colour_setting_saved_and_passed_to_watcher(self):
        args = self.panel.build_args()
        self.assertEqual(args[args.index("--subtitle-color") + 1], "auto")  # default
        self.panel.update_settings({"subtitle_color": "yellow"})  # not running -> just saves
        self.assertEqual(self.panel.settings["subtitle_color"], "yellow")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["subtitle_color"], "yellow")
        args = self.panel.build_args()
        self.assertEqual(args[args.index("--subtitle-color") + 1], "yellow")
        self.panel.update_settings({"subtitle_color": "#FFe000"})  # picked colour, normalised
        self.assertEqual(self.panel.settings["subtitle_color"], "#ffe000")
        self.assertEqual(self.panel.snapshot()["colour"], "#ffe000")
        for bad in ("klingon", "#12", "rgb(1,2,3)", ""):
            with self.assertRaises(ValueError):
                self.panel.update_settings({"subtitle_color": bad})
        self.assertEqual(self.panel.settings["subtitle_color"], "#ffe000")  # bad patch changed nothing

    def test_colour_switch_is_live_without_restart(self):
        seen = []

        def fake_args(start_paused=None):
            seen.append(start_paused)
            return [sys.executable, "-u", str(self.fake_watch)]

        self.panel.build_args = fake_args
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertTrue(wait_for(lambda: any("watching:" in l for l in self.panel.snapshot()["log"])))
        self.panel.set_read(True)
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["read"]))
        first = self.panel.proc
        self.panel.update_settings({"subtitle_color": "yellow"})  # default Auto -> Yellow
        # no restart: same watcher process, same start count, READ stays on
        self.assertIs(self.panel.proc, first)
        self.assertEqual(len(seen), 1)
        self.assertEqual(self.panel.settings["subtitle_color"], "yellow")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["subtitle_color"], "yellow")
        self.assertTrue(self.panel.snapshot()["read"])
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["colour"] == "yellow"))
        self.assertTrue(wait_for(lambda: any("[color] subtitle colour yellow" in l
                                             for l in self.panel.snapshot()["log"])))
        self.assertIs(self.panel.proc, first)
        self.panel.stop()

    def test_pick_colour_opens_eyedropper_and_saves_the_picked_colour(self):
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.panel.start()
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertTrue(wait_for(lambda: any("watching:" in l for l in self.panel.snapshot()["log"])))
        first = self.panel.proc
        self.panel.pick_colour()  # stdin "pick": the pill opens the NSColorSampler loupe
        # the watcher reports the picked pixel colour; the panel saves it live (no restart)
        self.assertTrue(wait_for(lambda: self.panel.settings["subtitle_color"] == "#ffe600"))
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["colour"] == "#ffe600"))
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["subtitle_color"], "#ffe600")
        self.assertIs(self.panel.proc, first)
        self.panel.stop()

    def test_pick_colour_requires_a_running_watcher(self):
        with self.assertRaises(RuntimeError):
            self.panel.pick_colour()
        with self.assertRaises(RuntimeError):
            self.panel.set_colour("yellow")
        with self.assertRaises(ValueError):
            self.panel.set_colour("klingon")


class HttpApiTests(_PanelCase):
    def setUp(self):
        super().setUp()
        self.panel.build_args = lambda *a, **k: [sys.executable, "-u", str(self.fake_watch)]
        self.server = web_gui.make_server(self.panel, "127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    def tearDown(self):
        try:
            self.server.shutdown()
        finally:
            self.server.server_close()
            self.thread.join(timeout=3)
        super().tearDown()

    def _request(self, path, method="GET", body=None, headers=None):
        data = None
        hdrs = dict(headers or {})
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read()

    def _json(self, path, method="GET", body=None, headers=None):
        code, _ctype, raw = self._request(path, method, body, headers)
        return code, json.loads(raw.decode("utf-8"))

    def test_index_page_served(self):
        code, ctype, raw = self._request("/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        html = raw.decode("utf-8")
        self.assertIn("RMSV", html)
        self.assertIn("api/state", html)
        self.assertIn("readPop", html)  # floating READ toggle
        self.assertIn("api/read", html)
        self.assertIn("resetPop", html)  # Latest Subtitle button
        self.assertIn("api/reset", html)
        self.assertIn("Latest Subtitle", html)
        self.assertNotIn("Read as", html)  # READ AS is fixed to Burmese and hidden from the UI
        self.assertNotIn("trSeg", html)
        # subtitle style control: Line | Phrase, live switch (Auto mode removed)
        for marker in ("styleSeg", "Subtitle style", "STYLE_NOTES", '["line", "Line"]',
                       '["stream", "Phrase"]'):
            self.assertIn(marker, html)
        self.assertIn('key: "style"', html)
        self.assertIn('{ id: "styleSeg", key: "style", options: [["line", "Line"], ["stream", "Phrase"]] }', html)
        self.assertNotIn("Full line", html)
        # subtitle colour control: Auto | White | Yellow + Get colour eyedropper (live switch)
        for marker in ("colourSeg", "Subtitle colour", "COLOUR_NOTES", '["auto", "Auto"]',
                       '["white", "White"]', '["yellow", "Yellow"]', "colourSwatch", "colourNote",
                       "pickColourBtn", "api/color/pick", 'key: "subtitle_color"', "Get colour"):
            self.assertIn(marker, html)
        # OCR rate options include the slow 1 fps choice for word-by-word captions
        self.assertIn('[1, "1 fps"]', html)
        self.assertIn("Phrase mode for rolling captions", html)
        # desktop-app additions: onboarding, About/Licences modal, Quit app, version
        for marker in ("setupBanner", "permBtn", "permCheckBtn", "aboutBtn", "aboutModal",
                       "quitBtn", "api/quit", "api/permission", "aboutVersion", "/icon.png"):
            self.assertIn(marker, html)
        self.assertIn("Powered by VoxNexus", html)
        self.assertIn("CC BY-NC-SA 4.0", html)
        # support (optional tip) + developer credit
        for marker in ("supportBtn", "supportLink", "donate-win.netlify.app", "Ko Win Htike",
                       "aboutDeveloper", "footDeveloper", "ကော်ဖီတိုက်ရန်", "nothing is unlocked",
                       "https://github.com/kowinhtike", "tiktok.com/@itbywinhtikeofficial",
                       "youtube.com/@itbywinhtikeofficial", "facebook.com/share/19mqnRka3D", "t.me/winailab"):
            self.assertIn(marker, html)

    def test_guide_button_and_modal(self):
        code, _ctype, raw = self._request("/")
        self.assertEqual(code, 200)
        html = raw.decode("utf-8")
        # Burmese Guide for new users, button sits between About and Start listening
        i_about = html.index('id="aboutBtn"')
        i_guide = html.index('id="guideBtn"')
        i_toggle = html.index('id="toggleBtn"')
        self.assertLess(i_about, i_guide)
        self.assertLess(i_guide, i_toggle)
        for marker in ("guideModal", "guideClose", "guideOk", "rmsv.guideSeen",
                       "အစပြုလမ်းညွှန်", "Screen Recording ခွင့်ပြုပါ", "Start listening နှိပ်ပါ",
                       "OCR engine ရွေးပါ", "READ ကို ON လုပ်ပါ", "Latest Subtitle",
                       "သိထားသင့်တာလေးများ", "နားလည်ပါပြီ"):
            self.assertIn(marker, html)
        self.assertIn("openGuide()", html)

    def test_tip_button_sits_between_guide_and_start(self):
        code, _ctype, raw = self._request("/")
        self.assertEqual(code, 200)
        html = raw.decode("utf-8")
        i_guide = html.index('id="guideBtn"')
        i_tip = html.index('id="tipBtn"')
        i_toggle = html.index('id="toggleBtn"')
        self.assertLess(i_guide, i_tip)
        self.assertLess(i_tip, i_toggle)
        seg = html[i_tip - 20:i_toggle]
        self.assertIn('class="btn-tea top-btn"', seg)
        self.assertIn('href="https://donate-win.netlify.app/"', seg)
        self.assertIn('target="_blank"', seg)
        self.assertIn('rel="noopener"', seg)
        self.assertIn("ကော်ဖီတိုက်ရန်", seg)
        self.assertIn('stroke="currentColor"', seg)  # inline SVG follows the gold text colour
        self.assertNotIn("☕", seg)  # no emoji in the button (its colours cannot be themed)
        # gold theme tokens + the support URL is synced into the top-bar button too
        self.assertIn("--tip: #ffd166", html)
        self.assertIn("--tip-strong: #ffe08a", html)
        self.assertIn(".btn-tea:hover", html)
        self.assertIn('"supportBtn", "supportLink", "tipBtn"', html)

    def test_state_has_app_fields_and_permission(self):
        code, st = self._json("/api/state")
        self.assertEqual(code, 200)
        self.assertEqual(st["version"], web_gui.paths.APP_VERSION)
        self.assertFalse(st["desktop"])  # no launcher quit callback in the plain web panel
        self.assertIsInstance(st["bundled"], bool)
        self.assertEqual(st["support"], web_gui.paths.SUPPORT_URL)
        self.assertEqual(st["developer"], "Ko Win Htike")
        self.assertEqual([item["name"] for item in st["social"]],
                         ["GitHub", "TikTok", "YouTube", "Facebook", "Telegram"])
        self.assertTrue(all(item["url"].startswith("https://") for item in st["social"]))
        self.assertIn("required", st["permission"])
        self.assertIn("screen", st["permission"])
        self.assertIn("platform", st["permission"])

    def test_icon_route_serves_the_app_icon(self):
        code, ctype, raw = self._request("/icon.png")
        self.assertEqual(code, 200)
        self.assertEqual(ctype, "image/png")
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
        code, ctype, raw = self._request("/favicon.ico")
        self.assertEqual(code, 200)
        self.assertEqual(ctype, "image/png")

    def test_permission_endpoint_check_allow_and_bad_action(self):
        fake = type("FakePerm", (), {
            "permission_required": lambda self: True,
            "screen_recording_status": lambda self: False,
            "calls": [],
        })()
        fake.request_screen_recording = lambda: fake.calls.append("request") or True
        fake.open_screen_recording_settings = lambda: fake.calls.append("open") or True
        with unittest.mock.patch.object(web_gui.backends, "permissions", return_value=fake):
            code, body = self._json("/api/permission", "POST", {"action": "check"})
            self.assertEqual(code, 200)
            self.assertIs(body["permission"]["screen"], False)
            self.assertTrue(body["permission"]["required"])
            self.assertEqual(fake.calls, [])

            code, body = self._json("/api/permission", "POST", {"action": "allow"})
            self.assertEqual(code, 200)
            self.assertEqual(fake.calls, ["request", "open"])

            code, body = self._json("/api/permission", "POST", {"action": "open_settings"})
            self.assertEqual(code, 200)
            self.assertEqual(fake.calls, ["request", "open", "open"])

            code, body = self._json("/api/permission", "POST", {"action": "dance"})
            self.assertEqual(code, 400)
            self.assertIn("error", body)

    def test_state_start_toggle_stop(self):
        code, st = self._json("/api/state")
        self.assertEqual(code, 200)
        self.assertFalse(st["running"])
        self.assertEqual(st["settings"]["ocr"], "english")
        self.assertIn("tank", st)
        self.assertIn("log", st)

        code, st = self._json("/api/start", "POST", {})
        self.assertEqual(code, 200)
        self.assertTrue(st["running"])
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["translated"] == "ဟယ်လို"))

        code, st = self._json("/api/toggle", "POST", {})
        self.assertEqual(code, 200)
        self.assertFalse(st["running"])
        self.assertEqual(st["status"], "OFF AIR")

    def test_settings_endpoint_and_errors(self):
        code, st = self._json("/api/settings", "POST", {"ocr": "burmese", "speed": 1.5, "idle": False})
        self.assertEqual(code, 200)
        self.assertEqual(st["settings"]["ocr"], "burmese")
        self.assertEqual(st["settings"]["speed"], 1.5)
        self.assertFalse(st["settings"]["idle"])
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["ocr"], "burmese")

        code, body = self._json("/api/settings", "POST", {"ocr": "klingon"})
        self.assertEqual(code, 400)
        self.assertIn("error", body)
        self.assertEqual(body["settings"]["ocr"], "burmese")

        code, body = self._json("/api/settings", "POST", {"translate": False})
        self.assertEqual(code, 400)
        self.assertIn("read-as", body["error"])
        self.assertTrue(body["settings"]["translate"])

        code, st = self._json("/api/settings", "POST", {"style": "stream"})
        self.assertEqual(code, 200)
        self.assertEqual(st["settings"]["style"], "stream")
        self.assertEqual(st["style"], "stream")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["style"], "stream")
        code, body = self._json("/api/settings", "POST", {"style": "klingon"})
        self.assertEqual(code, 400)
        self.assertIn("style", body["error"])
        self.assertEqual(body["settings"]["style"], "stream")

        code, st = self._json("/api/settings", "POST", {"subtitle_color": "#FFe000"})
        self.assertEqual(code, 200)
        self.assertEqual(st["settings"]["subtitle_color"], "#ffe000")
        self.assertEqual(st["colour"], "#ffe000")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["subtitle_color"], "#ffe000")
        code, body = self._json("/api/settings", "POST", {"subtitle_color": "klingon"})
        self.assertEqual(code, 400)
        self.assertIn("subtitle_color", body["error"])
        self.assertEqual(body["settings"]["subtitle_color"], "#ffe000")

    def test_color_pick_endpoint(self):
        # not running -> 409 (the eyedropper lives in the watcher's floating pill)
        code, body = self._json("/api/color/pick", "POST", {})
        self.assertEqual(code, 409)
        self.assertIn("error", body)
        # running: "pick" goes to the watcher, whose "[color] subtitle colour #ffe600" is saved
        code, st = self._json("/api/start", "POST", {})
        self.assertEqual(code, 200)
        self.assertTrue(wait_for(lambda: self.panel.proc is not None))
        self.assertTrue(wait_for(lambda: any("watching:" in l for l in self.panel.snapshot()["log"])))
        code, st = self._json("/api/color/pick", "POST", {})
        self.assertEqual(code, 200)
        self.assertTrue(wait_for(lambda: self.panel.settings["subtitle_color"] == "#ffe600"))
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["colour"] == "#ffe600"))
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["subtitle_color"], "#ffe600")

    def test_cross_origin_post_rejected(self):
        code, body = self._json("/api/start", "POST", {}, headers={"Origin": "http://evil.example"})
        self.assertEqual(code, 403)
        self.assertFalse(self.panel.snapshot()["running"])

    def test_read_endpoint(self):
        # not running -> 409
        code, body = self._json("/api/read", "POST", {"on": True})
        self.assertEqual(code, 409)
        self.assertIn("error", body)

        code, st = self._json("/api/start", "POST", {})
        self.assertEqual(code, 200)
        self.assertFalse(st["read"])  # Start press -> paused

        code, body = self._json("/api/read", "POST", {"on": "yes"})
        self.assertEqual(code, 400)
        self.assertIn("error", body)
        code, body = self._json("/api/read", "POST", {})
        self.assertEqual(code, 400)

        code, st = self._json("/api/read", "POST", {"on": True})
        self.assertEqual(code, 200)
        self.assertTrue(st["read"])
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["read"] and
                                 self.panel.snapshot()["status"] == "ON AIR — listening"))

        code, st = self._json("/api/read", "POST", {"on": False})
        self.assertEqual(code, 200)
        self.assertFalse(st["read"])
        self.assertTrue(wait_for(lambda: not self.panel.snapshot()["read"]))
        self.assertEqual(self.panel.snapshot()["status"], "PAUSED — READ is off")

    def test_reset_endpoint(self):
        # not running -> 409
        code, body = self._json("/api/reset", "POST", {})
        self.assertEqual(code, 409)
        self.assertIn("error", body)

        code, st = self._json("/api/start", "POST", {})
        self.assertEqual(code, 200)
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["speak"] != "—"))

        code, st = self._json("/api/reset", "POST", {})
        self.assertEqual(code, 200)
        self.assertTrue(wait_for(lambda: any("[reset]" in line for line in self.panel.snapshot()["log"])))
        self.assertTrue(wait_for(lambda: self.panel.snapshot()["speak"] == "—"))
        self.assertEqual(self.panel.snapshot()["heard"], "—")
        self.assertEqual(self.panel.snapshot()["translated"], "—")

    def test_unknown_route_is_404(self):
        code, _ctype, _raw = self._request("/api/nope")
        self.assertEqual(code, 404)
        code, _ctype, _raw = self._request("/api/nope", "POST", {})
        self.assertEqual(code, 404)


class PanelStateResetTests(unittest.TestCase):
    def test_reset_for_start_and_stop(self):
        st = panel_core.PanelState()
        st.feed("  -> tank: hello  (queue 1)")
        st.feed("  [my] ဟယ်လို")
        st.feed('  [tank] {"queue": ["hello"]}')
        self.assertEqual(st.speak, "hello")
        st.reset_for_stop()
        self.assertEqual(st.status_text, "OFF AIR")
        self.assertEqual(st.translated, "—")
        self.assertEqual(st.speak, "—")
        self.assertEqual(st.heard, "—")
        self.assertEqual(st.tank_state, {})
        st.reset_for_start()
        self.assertEqual(st.status_text, "STARTING…")
        self.assertEqual(st.status_tone, "warn")
        self.assertEqual(st.speak, "—")
        self.assertEqual(st.heard, "—")

    def test_gate_paused_and_reading_on_status(self):
        st = panel_core.PanelState()
        st.reset_for_start()
        st.feed("watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision")
        self.assertEqual(st.status_text, "ON AIR — listening")
        self.assertEqual(st.hint, "x=1 y=2 w=300 h=100")
        st.feed("  [gate] reading paused")
        self.assertEqual(st.status_text, "PAUSED — READ is off")
        self.assertEqual(st.status_tone, "warn")
        self.assertFalse(st.reading)
        self.assertEqual(st.hint, "x=1 y=2 w=300 h=100")  # frame rect stays visible
        st.feed("  [gate] reading on")
        self.assertEqual(st.status_text, "ON AIR — listening")
        self.assertEqual(st.status_tone, "ok")
        self.assertTrue(st.reading)
        st.reset_for_stop()
        self.assertFalse(st.reading)
        # a gate line must not be mistaken for OCR text or a continuation of an OCR block
        st.feed("[12:00:00] Hello there")
        st.feed("  [gate] reading paused")
        self.assertEqual(st.heard, "Hello there")

    def test_start_grace_period_countdown_status(self):
        st = panel_core.PanelState()
        st.reset_for_start()
        st.feed("watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision")
        self.assertEqual(st.status_text, "ON AIR — listening")
        self.assertEqual(st.hint, "x=1 y=2 w=300 h=100")
        st.feed("  [delay] 9 s until reading starts — switch to your video")
        self.assertEqual(st.status_text, "WAITING 9 s — switch to your video")
        self.assertEqual(st.status_tone, "warn")
        self.assertEqual(st.hint, "x=1 y=2 w=300 h=100")  # frame rect stays visible
        self.assertEqual(st.heard, "—")  # nothing read yet
        st.feed("  [delay] 3 s until reading starts")
        self.assertEqual(st.status_text, "WAITING 3 s — switch to your video")
        st.feed("  [delay] reading now")
        self.assertEqual(st.status_text, "ON AIR — listening")
        self.assertEqual(st.status_tone, "ok")
        # a delay line must not be mistaken for OCR text or a continuation of an OCR block
        st.feed("[12:00:00] Hello there")
        st.feed("  [delay] 1 s until reading starts")
        self.assertEqual(st.heard, "Hello there")

    def test_ocr_line_reports_the_engine(self):
        st = panel_core.PanelState()
        self.assertIsNone(st.ocr)
        self.assertEqual(st.feed("  [ocr] engine english"), {"ocr"})
        self.assertEqual(st.ocr, "english")
        self.assertEqual(st.feed("  [ocr] engine burmese"), {"ocr"})
        self.assertEqual(st.ocr, "burmese")
        self.assertEqual(st.feed("  [ocr] engine klingon"), set())  # unknown mode ignored
        self.assertEqual(st.ocr, "burmese")
        self.assertEqual(st.heard, "—")  # not mistaken for OCR text
        st.reset_for_start()
        self.assertIsNone(st.ocr)
        st.feed("  [ocr] engine english")
        st.reset_for_stop()
        self.assertIsNone(st.ocr)

    def test_style_line_reports_the_style(self):
        st = panel_core.PanelState()
        self.assertIsNone(st.style)
        self.assertEqual(st.feed("  [style] subtitle style line"), {"style"})
        self.assertEqual(st.style, "line")
        self.assertEqual(st.feed("  [style] subtitle style stream"), {"style"})
        self.assertEqual(st.style, "stream")
        self.assertEqual(st.feed("  [style] subtitle style klingon"), set())  # unknown ignored
        self.assertEqual(st.style, "stream")
        self.assertEqual(st.feed("  [style] something else"), set())
        self.assertEqual(st.heard, "—")  # not mistaken for OCR text
        self.assertEqual(st.status_text, "OFF AIR")
        st.reset_for_start()
        self.assertIsNone(st.style)
        self.assertEqual(st.feed("  [style] subtitle style auto"), set())  # removed style ignored
        self.assertIsNone(st.style)
        st.reset_for_stop()
        self.assertIsNone(st.style)

    def test_color_line_reports_the_colour(self):
        st = panel_core.PanelState()
        self.assertIsNone(st.colour)
        self.assertEqual(st.feed("  [color] subtitle colour auto"), {"colour"})
        self.assertEqual(st.colour, "auto")
        self.assertEqual(st.feed("  [color] subtitle colour yellow"), {"colour"})
        self.assertEqual(st.colour, "yellow")
        self.assertEqual(st.feed("  [color] subtitle colour #FFe000"), {"colour"})
        self.assertEqual(st.colour, "#ffe000")
        self.assertEqual(st.feed("  [color] subtitle colour #ffe000"), set())  # unchanged -> no event
        self.assertEqual(st.feed("  [color] pick cancelled"), set())  # cancel: no colour line
        self.assertEqual(st.colour, "#ffe000")
        self.assertEqual(st.feed("  [color] something else"), set())
        self.assertEqual(st.heard, "—")  # not mistaken for OCR text
        self.assertEqual(st.status_text, "OFF AIR")
        st.reset_for_start()
        self.assertIsNone(st.colour)
        st.feed("  [color] subtitle colour white")
        self.assertEqual(st.colour, "white")
        st.reset_for_stop()
        self.assertIsNone(st.colour)


if __name__ == "__main__":
    unittest.main()
