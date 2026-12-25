"""Regression tests for the panel's watcher-output parser (RadioApp._handle_line)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import panel_core  # noqa: E402
import radio_gui  # noqa: E402


class _Var:
    def __init__(self):
        self.value = ""

    def set(self, v):
        self.value = v


def make_app():
    app = radio_gui.RadioApp.__new__(radio_gui.RadioApp)
    app.state = panel_core.PanelState()
    app.heard_var = _Var()
    app.translated_var = _Var()
    app.speak_var = _Var()
    app.hint_var = _Var()
    app.tank_state = {}
    app.status = []
    app.renders = 0
    app._set_status = lambda *a, **k: app.status.append(a)
    app._render_tank = lambda: setattr(app, "renders", app.renders + 1)
    app._read_on = False
    app.read_var = _Var()
    app.read_chk = type("_Chk", (), {"config": lambda self, **k: None})()
    return app


class GuiParseTests(unittest.TestCase):
    def test_two_line_ocr_block_joined(self):
        app = make_app()
        for line in ("[12:00:00] line one", "line two  | scores 0.98 0.96", ""):
            app._handle_line(line)
        self.assertEqual(app.heard_var.value, "line one / line two")
        self.assertFalse(app.state._heard_open)

    def test_single_line_block(self):
        app = make_app()
        for line in ("[12:00:01] only line  | scores 0.90", ""):
            app._handle_line(line)
        self.assertEqual(app.heard_var.value, "only line")
        self.assertFalse(app.state._heard_open)

    def test_new_block_replaces_previous(self):
        app = make_app()
        for line in ("[12:00:00] first  | scores 0.9", "", "[12:00:02] second  | scores 0.9", ""):
            app._handle_line(line)
        self.assertEqual(app.heard_var.value, "second")

    def test_no_text_closes_block(self):
        app = make_app()
        app._handle_line("[12:00:05] (no text)")
        self.assertFalse(app.state._heard_open)
        self.assertEqual(app.heard_var.value, "")

    def test_tank_json_updates_state_and_renders(self):
        app = make_app()
        payload = '{"pending": "hold", "stable": 2, "queue": ["a", "b"], "spoken": ["z"], "dropped": 0, "synth": "a", "play": "a"}'
        app._handle_line("  [tank] " + payload)
        self.assertEqual(app.tank_state["queue"], ["a", "b"])
        self.assertEqual(app.tank_state["pending"], "hold")
        self.assertEqual(app.renders, 1)

    def test_watching_line_sets_status_and_hint(self):
        app = make_app()
        app._handle_line("watching: x=-19 y=-640 w=1256 h=239  |  interval: 0.250s  |  engine: burmese")
        self.assertEqual(app.hint_var.value, "x=-19 y=-640 w=1256 h=239")
        self.assertIn("ON AIR", app.status[-1][0])

    def test_tank_and_speak_lines_update_speak_text(self):
        app = make_app()
        app._handle_line("  -> tank: မင်္ဂလာပါ  (queue 1)")
        self.assertEqual(app.speak_var.value, "မင်္ဂလာပါ")
        app._handle_line("  >> speak: မင်္ဂလာပါ")
        self.assertEqual(app.speak_var.value, "မင်္ဂလာပါ")
        self.assertIn("speaking", app.status[-1][0])

    def test_error_line_marks_error(self):
        app = make_app()
        app._handle_line("Traceback (most recent call last):")
        self.assertIn("ERROR", app.status[-1][0])

    def test_vision_two_line_block_without_scores_joined(self):
        app = make_app()
        for line in ("[12:00:00] line one", "line two", ""):
            app._handle_line(line)
        self.assertEqual(app.heard_var.value, "line one / line two")
        self.assertFalse(app.state._heard_open)

    def test_build_args_follows_ocr_engine_setting(self):
        app = make_app()
        app.settings = {"speed": 1.4, "fps": 4, "idle": True, "ocr": "english"}
        args = app.build_args()
        self.assertEqual(args[args.index("--engine") + 1], "vision")
        self.assertEqual(args[args.index("--lang") + 1], "en-US")
        self.assertIn("--translate", args)  # English mode translates to Burmese by default
        self.assertIn("--start-paused", args)  # START press -> frame on screen, reading paused
        self.assertNotIn("--start-delay", args)
        self.assertNotIn("--start-paused", app.build_args(start_paused=False))  # restart: keep reading
        app.settings["ocr"] = "burmese"
        args = app.build_args()
        self.assertEqual(args[args.index("--engine") + 1], "burmese")
        self.assertNotIn("--lang", args)
        self.assertNotIn("--translate", args)

    def test_gate_lines_update_status_and_read_var(self):
        app = make_app()
        app._handle_line("watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision")
        app._handle_line("  [gate] reading paused")
        self.assertEqual(app.status[-1][0], "PAUSED — READ is off")
        self.assertFalse(app._read_on)
        self.assertFalse(app.read_var.value)
        app._handle_line("  [gate] reading on")
        self.assertEqual(app.status[-1][0], "ON AIR — listening")
        self.assertTrue(app._read_on)
        self.assertTrue(app.read_var.value)

    def test_build_args_translate_cannot_be_switched_off(self):
        # READ AS is fixed to Burmese: even a stale translate=False must not drop --translate
        app = make_app()
        app.settings = {"speed": 1.4, "fps": 4, "idle": True, "ocr": "english", "translate": False}
        args = app.build_args()
        self.assertEqual(args[args.index("--engine") + 1], "vision")
        self.assertIn("--translate", args)

    def test_translated_line_stays_until_next_translation(self):
        app = make_app()
        for line in ("[12:00:00] Where are you going?", "  [my] မင်း ဘယ်သွားနေတာလဲ။", ""):
            app._handle_line(line)
        self.assertEqual(app.heard_var.value, "Where are you going?")
        self.assertEqual(app.translated_var.value, "မင်း ဘယ်သွားနေတာလဲ။")
        self.assertFalse(app.state._heard_open)
        # translation now happens at TTS time: a new OCR block (next subtitle appearing
        # while the previous line is still being read) must not clear it
        app._handle_line("[12:00:02] Next subtitle")
        self.assertEqual(app.translated_var.value, "မင်း ဘယ်သွားနေတာလဲ။")
        # ... it changes only when the next line is translated for TTS
        app._handle_line("  [my] နောက်တစ်ကြောင်း။")
        self.assertEqual(app.translated_var.value, "နောက်တစ်ကြောင်း။")

    def test_reset_line_clears_transcript_and_keeps_reading(self):
        app = make_app()
        app._handle_line("watching: x=1 y=2 w=300 h=100  |  interval: 0.250s  |  engine: vision")
        app._handle_line("  [gate] reading on")
        app._handle_line("[12:00:00] Wrong window text")
        app._handle_line("  [my] မှားဖတ်ထားသော")
        app._handle_line("  >> speak: မှားဖတ်ထားသော")
        app._handle_line('  [tank] {"pending": "", "stable": 0, "queue": ["old"], "spoken": ["old"]}')
        app._handle_line("  [reset] old text cleared (queued 1, speaking 1)")
        self.assertEqual(app.state.heard, "—")
        self.assertEqual(app.state.translated, "—")
        self.assertEqual(app.state.speak, "—")
        self.assertEqual(app.state.tank_state["queue"], [])
        self.assertEqual(app.state.tank_state["spoken"], [])
        self.assertEqual(app.state.status_text, "ON AIR — listening")
        self.assertTrue(app.state.reading)

    def test_translate_engine_lines_are_ignored_by_ocr_block(self):
        app = make_app()
        for line in ("[12:00:00] line one", "line two", "  [my] မြန်မာ", ""):
            app._handle_line(line)
        self.assertEqual(app.heard_var.value, "line one / line two")
        self.assertEqual(app.translated_var.value, "မြန်မာ")

    def test_ocr_line_calls_set_ocr_with_the_new_engine(self):
        app = make_app()
        calls = []
        app._set_ocr = calls.append
        app._handle_line("  [ocr] engine english")
        self.assertEqual(app.state.ocr, "english")
        self.assertEqual(calls, ["english"])
        app._handle_line("  [ocr] engine burmese")
        self.assertEqual(app.state.ocr, "burmese")
        self.assertEqual(calls, ["english", "burmese"])
        app._handle_line("  [ocr] engine klingon")  # unknown mode is ignored
        self.assertEqual(calls, ["english", "burmese"])
        # the OCR line is not mistaken for OCR text or a heard-block continuation
        self.assertEqual(app.heard_var.value, "")
        self.assertEqual(app.status, [])

    def test_build_args_passes_the_subtitle_style(self):
        app = make_app()
        app.settings = {"speed": 1.4, "fps": 4, "idle": True, "ocr": "burmese"}
        args = app.build_args()
        self.assertEqual(args[args.index("--style") + 1], "line")  # default
        self.assertNotIn("--tail-frames", args)  # removed with Auto mode
        app.settings["style"] = "stream"
        args = app.build_args()
        self.assertEqual(args[args.index("--style") + 1], "stream")
        app.settings["style"] = "klingon"  # stale value falls back to Line
        args = app.build_args()
        self.assertEqual(args[args.index("--style") + 1], "line")
        app.settings["style"] = "auto"  # the old default (stale radio.json) -> Line
        args = app.build_args()
        self.assertEqual(args[args.index("--style") + 1], "line")

    def test_style_line_calls_set_style_with_the_new_style(self):
        app = make_app()
        calls = []
        app._set_style = calls.append
        app._handle_line("  [style] subtitle style line")
        self.assertEqual(app.state.style, "line")
        self.assertEqual(calls, ["line"])
        app._handle_line("  [style] subtitle style stream")
        self.assertEqual(app.state.style, "stream")
        self.assertEqual(calls, ["line", "stream"])
        app._handle_line("  [style] subtitle style klingon")  # unknown style is ignored
        self.assertEqual(calls, ["line", "stream"])
        self.assertEqual(app.heard_var.value, "")  # not mistaken for OCR text
        self.assertEqual(app.status, [])

    def test_set_style_switches_live_and_never_restarts(self):
        app = make_app()
        app.settings = {"style": "line"}
        saved = []
        app._save = lambda: saved.append(dict(app.settings))
        app._refresh_buttons = lambda: None
        writes = []

        class _In:
            def write(self, s):
                writes.append(s)

            def flush(self):
                pass

        app.proc = type("_P", (), {"stdin": _In()})()
        restarts = []
        app._restart_if_running = lambda: restarts.append(True)
        app._set_style("stream")
        self.assertEqual(writes, ["style stream\n"])  # live stdin command
        self.assertEqual(app.settings["style"], "stream")
        self.assertEqual(len(saved), 1)
        self.assertEqual(restarts, [])  # no restart
        app._set_style("stream")  # unchanged -> nothing sent
        self.assertEqual(writes, ["style stream\n"])
        app._set_style("klingon")  # unknown -> ignored
        app._set_style("auto")  # removed style -> ignored
        self.assertEqual(app.settings["style"], "stream")
        self.assertEqual(len(saved), 1)
        app.proc = None  # not running: saves the setting for the next start
        app._set_style("line")
        self.assertEqual(app.settings["style"], "line")
        self.assertEqual(writes, ["style stream\n"])
        self.assertEqual(restarts, [])

    # ---- subtitle colour (auto | white | yellow | #rrggbb): live switch + eyedropper ---------
    def test_build_args_passes_the_subtitle_colour(self):
        app = make_app()
        app.settings = {"speed": 1.4, "fps": 4, "idle": True, "ocr": "burmese"}
        args = app.build_args()
        self.assertEqual(args[args.index("--subtitle-color") + 1], "auto")  # default
        app.settings["subtitle_color"] = "yellow"
        args = app.build_args()
        self.assertEqual(args[args.index("--subtitle-color") + 1], "yellow")
        app.settings["subtitle_color"] = "#FFe000"
        args = app.build_args()
        self.assertEqual(args[args.index("--subtitle-color") + 1], "#ffe000")
        app.settings["subtitle_color"] = "klingon"  # stale / unknown value falls back to Auto
        args = app.build_args()
        self.assertEqual(args[args.index("--subtitle-color") + 1], "auto")

    def test_colour_line_calls_set_colour_with_the_new_colour(self):
        app = make_app()
        calls = []
        app._set_colour = calls.append
        app._handle_line("  [color] subtitle colour auto")
        self.assertEqual(app.state.colour, "auto")
        self.assertEqual(calls, ["auto"])
        app._handle_line("  [color] subtitle colour #FFe000")
        self.assertEqual(app.state.colour, "#ffe000")
        self.assertEqual(calls, ["auto", "#ffe000"])
        app._handle_line("  [color] pick cancelled")  # cancel: no colour reported
        app._handle_line("  [color] something else")
        self.assertEqual(calls, ["auto", "#ffe000"])
        self.assertEqual(app.heard_var.value, "")  # not mistaken for OCR text
        self.assertEqual(app.status, [])

    def test_set_colour_switches_live_and_never_restarts(self):
        app = make_app()
        app.settings = {"subtitle_color": "auto"}
        saved = []
        app._save = lambda: saved.append(dict(app.settings))
        app._refresh_buttons = lambda: None
        writes = []

        class _In:
            def write(self, s):
                writes.append(s)

            def flush(self):
                pass

        app.proc = type("_P", (), {"stdin": _In()})()
        restarts = []
        app._restart_if_running = lambda: restarts.append(True)
        app._set_colour("yellow")
        self.assertEqual(writes, ["color yellow\n"])  # live stdin command
        self.assertEqual(app.settings["subtitle_color"], "yellow")
        self.assertEqual(len(saved), 1)
        self.assertEqual(restarts, [])  # no restart
        app._set_colour("yellow")  # unchanged -> nothing sent
        self.assertEqual(writes, ["color yellow\n"])
        app._set_colour("klingon")  # unknown -> ignored
        app._set_colour("#12")
        self.assertEqual(app.settings["subtitle_color"], "yellow")
        self.assertEqual(len(saved), 1)
        app._set_colour("#FFe000")  # picked colour is normalised
        self.assertEqual(app.settings["subtitle_color"], "#ffe000")
        self.assertEqual(writes, ["color yellow\n", "color #ffe000\n"])
        app.proc = None  # not running: saves the setting for the next start
        app._set_colour("auto")
        self.assertEqual(app.settings["subtitle_color"], "auto")
        self.assertEqual(len(writes), 2)
        self.assertEqual(restarts, [])

    def test_pick_colour_sends_pick_to_the_watcher(self):
        app = make_app()
        writes = []

        class _In:
            def write(self, s):
                writes.append(s)

            def flush(self):
                pass

        app.proc = type("_P", (), {"stdin": _In()})()
        app._pick_colour()
        self.assertEqual(writes, ["pick\n"])  # the watcher's pill opens the NSColorSampler loupe
        app.proc = None
        app._pick_colour()  # not running -> harmless no-op
        self.assertEqual(writes, ["pick\n"])


if __name__ == "__main__":
    unittest.main()
