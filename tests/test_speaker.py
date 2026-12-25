"""Speaker tests: the tank holds OCR text, translation happens once per line right before TTS."""
import contextlib
import io
import sys
import threading
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from text_tank import TextTank  # noqa: E402
from watch import (ColourControl, ResetControl, Speaker, StyleControl, UsedTextLedger,  # noqa: E402
                   _grace_wait, _set_read, _stdin_control)


class FakeTTS:
    def __init__(self):
        self.spoken = []

    def speak(self, text, play=False, speed=1.0):
        self.spoken.append(text)
        return "/tmp/realtime-vision-fake.wav"


class SpeakerTests(unittest.TestCase):
    def make_speaker(self, translate=None, expect=1):
        tank = TextTank(stable_frames=2, duplicate=0.85)
        tts = FakeTTS()
        done = threading.Event()
        played = []

        def play(_path):
            played.append(True)
            if len(played) >= expect:
                done.set()

        speaker = Speaker(tts, tank, speed=1.3, play_audio=play, translate=translate)
        speaker.start()
        return tank, tts, speaker, done, played

    def test_tank_keeps_english_and_translation_runs_once_per_queued_line(self):
        calls = []

        def translate(text):
            calls.append(text)
            return "မြန်မာ " + text

        tank, tts, speaker, done, _played = self.make_speaker(translate, expect=2)
        line = "Where are you going?"
        for _ in range(6):  # OCR repeats the same subtitle every frame
            tank.feed(line, trusted=True)
        tank.feed("Don't move.", trusted=True)
        self.assertTrue(done.wait(5), "speaker did not speak both lines")
        # each queued line was translated exactly once (not once per OCR frame)
        self.assertEqual(calls, [line, "Don't move."])
        self.assertEqual(tts.spoken, ["မြန်မာ Where are you going?", "မြန်မာ Don't move."])
        # the tank itself still holds the English source text
        self.assertEqual(speaker.synth_text, "Don't move.")
        self.assertEqual(tank.snapshot()["queue"], [])

    def test_volatile_translations_do_not_cause_repeats(self):
        # a translator whose output differs a little every call: the English tank text is
        # deduplicated first, so the line is still spoken only once
        counter = {"n": 0}

        def wobbly(text):
            counter["n"] += 1
            return f"မြန်မာ {text} ({counter['n']})"

        tank, tts, _speaker, done, _played = self.make_speaker(wobbly, expect=1)
        for _ in range(5):
            tank.feed("I never thought it would end like this.", trusted=True)
        self.assertTrue(done.wait(5))
        self.assertEqual(len(tts.spoken), 1)
        self.assertEqual(counter["n"], 1)

    def test_translation_failure_falls_back_to_original_text(self):
        def broken(_text):
            raise RuntimeError("engine down")

        tank, tts, _speaker, done, _played = self.make_speaker(broken, expect=1)
        tank.feed("Run!", trusted=True)
        self.assertTrue(done.wait(5))
        self.assertEqual(tts.spoken, ["Run!"])

    def test_without_translator_text_is_spoken_as_is(self):
        tank, tts, _speaker, done, _played = self.make_speaker(None, expect=1)
        tank.feed("Thank you for everything.", trusted=True)
        self.assertTrue(done.wait(5))
        self.assertEqual(tts.spoken, ["Thank you for everything."])

    def test_literary_ending_becomes_spoken_before_tts(self):
        # the translator ends sentences with the literary "သည်။" — TTS must get "ပါတယ်။" or "တယ်။"
        def translate(_text):
            return "ဒါက ကောင်းသည်။ ဒါက မကောင်းပါသည်။"

        tank, tts, _speaker, done, _played = self.make_speaker(translate, expect=1)
        with unittest.mock.patch("spoken_style.random.choice", return_value="ပါတယ်။"):
            tank.feed("This is good. This is not good.", trusted=True)
            self.assertTrue(done.wait(5))
        self.assertEqual(tts.spoken, ["ဒါက ကောင်းပါတယ်။ ဒါက မကောင်းပါတယ်။"])

        tank, tts, _speaker, done, _played = self.make_speaker(translate, expect=1)
        with unittest.mock.patch("spoken_style.random.choice", return_value="တယ်။"):
            tank.feed("This is good. This is not good.", trusted=True)
            self.assertTrue(done.wait(5))
        self.assertEqual(tts.spoken, ["ဒါက ကောင်းတယ်။ ဒါက မကောင်းပါတယ်။"])

    def test_three_failures_disable_translator(self):
        calls = {"n": 0}

        def broken(_text):
            calls["n"] += 1
            raise RuntimeError("engine down")

        tank, tts, speaker, done, _played = self.make_speaker(broken, expect=3)
        for line in ("Run!", "Wait for me!", "Don't move."):
            tank.feed(line, trusted=True)
        self.assertTrue(done.wait(5))
        self.assertEqual(tts.spoken, ["Run!", "Wait for me!", "Don't move."])
        self.assertIsNone(speaker._translate)
        self.assertEqual(calls["n"], 3)


class SpeakerClearTests(unittest.TestCase):
    """"Latest Subtitle": clear() cuts off the playing line, drops waiting WAVs and old syntheses."""

    def test_clear_stops_current_playback_and_drops_waiting_wavs(self):
        tank = TextTank(stable_frames=2, duplicate=0.85)
        tts = FakeTTS()
        started = threading.Event()
        stopped = threading.Event()
        release = threading.Event()
        played = []

        def play(path, stop_event=None):
            played.append(path)
            started.set()
            while not release.is_set():
                if stop_event is not None and stop_event.is_set():
                    stopped.set()
                    return
                time.sleep(0.01)

        speaker = Speaker(tts, tank, speed=1.3, play_audio=play)
        speaker.start()
        tank.feed("First line.", trusted=True)
        self.assertTrue(started.wait(5), "first line did not start playing")
        tank.feed("Second line.", trusted=True)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and len(tts.spoken) < 2:
            time.sleep(0.01)
        self.assertEqual(tts.spoken, ["First line.", "Second line."])
        dropped = speaker.clear()
        self.assertTrue(stopped.wait(2), "the line that was playing was not stopped")
        self.assertEqual(dropped, 2)  # 1 playing + 1 waiting WAV
        self.assertEqual(speaker.play_text, "")
        self.assertEqual(speaker.synth_text, "")
        release.set()
        time.sleep(0.25)
        self.assertEqual(len(played), 1)  # the waiting WAV was dropped, never played
        self.assertEqual(tank.snapshot()["spoken"], [])

    def test_line_being_synthesized_when_cleared_is_dropped(self):
        tank = TextTank(stable_frames=2, duplicate=0.85)
        in_synth = threading.Event()
        release = threading.Event()

        class SlowTTS:
            def __init__(self):
                self.spoken = []

            def speak(self, text, play=False, speed=1.0):
                self.spoken.append(text)
                in_synth.set()
                release.wait(5)
                return "/tmp/realtime-vision-fake.wav"

        tts = SlowTTS()
        played = []
        speaker = Speaker(tts, tank, speed=1.3, play_audio=lambda p: played.append(p))
        speaker.start()
        tank.feed("Old line.", trusted=True)
        self.assertTrue(in_synth.wait(5))
        speaker.clear()  # while "Old line." is still being synthesized
        release.set()
        time.sleep(0.3)
        self.assertEqual(tts.spoken, ["Old line."])
        self.assertEqual(played, [])  # synthesized but dropped: never spoken
        # a new line after the clear still works
        tank.feed("New line.", trusted=True)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not played:
            time.sleep(0.01)
        self.assertEqual(tts.spoken, ["Old line.", "New line."])
        self.assertEqual(played, ["/tmp/realtime-vision-fake.wav"])


class ReadGateSpeakerTests(unittest.TestCase):
    """READ off = silence: the speaker waits while the gate is closed and never plays old tank text."""

    def test_gate_closed_blocks_synthesis_until_read_is_on(self):
        gate = threading.Event()  # cleared = READ off
        tank = TextTank(stable_frames=2, duplicate=0.85)
        tts = FakeTTS()
        played = []
        speaker = Speaker(tts, tank, speed=1.3, play_audio=lambda p: played.append(p), gate=gate)
        speaker.start()
        tank.feed("First line.", trusted=True)
        time.sleep(0.3)
        self.assertEqual(tts.spoken, [])  # READ off: not even synthesized
        self.assertEqual(played, [])
        gate.set()  # READ on -> the queued line is read now
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not played:
            time.sleep(0.01)
        self.assertEqual(tts.spoken, ["First line."])
        self.assertEqual(len(played), 1)

    def test_read_off_silences_queued_and_playing_lines(self):
        gate = threading.Event()
        gate.set()
        tank = TextTank(stable_frames=2, duplicate=0.85)
        tts = FakeTTS()
        played = []
        speaker = Speaker(tts, tank, speed=1.3, play_audio=lambda p: played.append(p), gate=gate)
        speaker.start()
        tank.feed("First line.", trusted=True)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not played:
            time.sleep(0.01)
        self.assertEqual(tts.spoken, ["First line."])
        # READ off (what _set_read does): close the gate, then clear like Latest Subtitle
        gate.clear()
        speaker.clear()
        # even a line that slips into the tank while READ is off is dropped, never spoken
        tank.feed("Second line.", trusted=True)
        tank.feed("Third line.", trusted=True)
        time.sleep(0.3)
        self.assertEqual(played, ["/tmp/realtime-vision-fake.wav"])  # only the first line
        self.assertEqual(tts.spoken, ["First line."])
        # READ on again: the next subtitle is read normally
        gate.set()
        tank.feed("Fourth line.", trusted=True)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and len(played) < 2:
            time.sleep(0.01)
        self.assertEqual(tts.spoken, ["First line.", "Fourth line."])
        self.assertEqual(len(played), 2)


class UsedTextLedgerTests(unittest.TestCase):
    """Used-text tank: the secondary pre-TTS check that stops repeated / overlapped words."""

    def test_skip_and_trim_rules(self):
        clock = [100.0]
        ledger = UsedTextLedger(maxlen=10, ttl=8.0, clock=lambda: clock[0])
        self.assertEqual(ledger.check("I think"), ("ok", "I think"))
        ledger.add("I think")
        self.assertEqual(ledger.check("I think"), ("skip", ""))  # same line again
        self.assertEqual(ledger.check("think"), ("skip", ""))  # piece of a just-spoken line
        self.assertEqual(ledger.check("think so."), ("trim", "so."))  # overlap trimmed
        self.assertEqual(ledger.check("I think so."), ("trim", "so."))
        self.assertEqual(ledger.check("No!"), ("ok", "No!"))
        self.assertEqual(ledger.check("Something else entirely"), ("ok", "Something else entirely"))

    def test_trimmed_tail_that_was_already_spoken_is_skipped(self):
        ledger = UsedTextLedger(clock=lambda: 100.0)
        ledger.add("I think")
        ledger.add("so.")
        self.assertEqual(ledger.check("I think so."), ("skip", ""))

    def test_short_common_word_repeated_later_is_spoken_again(self):
        clock = [100.0]
        ledger = UsedTextLedger(ttl=8.0, short_ttl=2.0, clock=lambda: clock[0])
        ledger.add("We")
        ledger.add("don't")
        clock[0] = 103.0  # 3 s later, other words in between: "we" is a new word now
        self.assertEqual(ledger.check("we go now."), ("ok", "we go now."))
        ledger.add("No!")
        clock[0] = 103.5
        self.assertEqual(ledger.check("No!"), ("skip", ""))  # immediate duplicate is skipped
        clock[0] = 106.0
        self.assertEqual(ledger.check("No!"), ("ok", "No!"))  # deliberate repeat later is spoken

    def test_entries_expire_after_ttl_and_keep_only_maxlen(self):
        clock = [100.0]
        ledger = UsedTextLedger(maxlen=3, ttl=8.0, clock=lambda: clock[0])
        for line in ("one two", "three four", "five six", "seven eight"):
            ledger.add(line)
        self.assertEqual(len(ledger), 3)
        self.assertEqual(ledger.texts(), ["three four", "five six", "seven eight"])
        self.assertEqual(ledger.check("one two"), ("ok", "one two"))  # evicted (maxlen)
        clock[0] = 109.0
        self.assertEqual(ledger.check("three four"), ("ok", "three four"))  # older than ttl
        ledger.clear()
        self.assertEqual(len(ledger), 0)

    def test_discard_undoes_an_added_entry(self):
        ledger = UsedTextLedger(clock=lambda: 100.0)
        entry = ledger.add("I think")
        self.assertEqual(ledger.check("I think"), ("skip", ""))
        ledger.discard(entry)
        self.assertEqual(ledger.check("I think"), ("ok", "I think"))


class _ListTank:
    """Minimal tank stand-in that hands out the given lines once each."""

    def __init__(self, items):
        self._items = list(items)
        self._cond = threading.Condition()
        self._epoch = 0
        self.taken_epoch = 0

    def take(self):
        with self._cond:
            while not self._items:
                self._cond.wait()
            self.taken_epoch = self._epoch
            return self._items.pop(0)

    def push(self, item):
        with self._cond:
            self._items.append(item)
            self._cond.notify_all()

    def epoch(self):
        return self._epoch

    def queue_size(self):
        return len(self._items)

    def clear(self):
        with self._cond:
            self._epoch += 1
            self._items.clear()


class SpeakerLedgerTests(unittest.TestCase):
    """The speaker checks the used-text ledger before translation / TTS."""

    def test_repeated_and_overlapping_lines_are_not_spoken_twice(self):
        tank = _ListTank(["I think", "think so.", "think", "I think so.", "No!", "No!"])
        tts = FakeTTS()
        played = []
        done = threading.Event()

        def play(_path):
            played.append(True)
            if len(played) >= 3:
                done.set()

        speaker = Speaker(tts, tank, speed=1.3, play_audio=play)
        speaker.start()
        self.assertTrue(done.wait(5), "expected three spoken lines")
        time.sleep(0.3)
        self.assertEqual(tts.spoken, ["I think", "so.", "No!"])
        self.assertEqual(played, [True, True, True])

    def test_clear_wipes_the_ledger(self):
        tank = _ListTank(["No!", "No!"])
        tts = FakeTTS()
        played = []
        first = threading.Event()
        second = threading.Event()

        def play(_path):
            played.append(True)
            if len(played) == 1:
                first.set()
            elif len(played) == 2:
                second.set()

        speaker = Speaker(tts, tank, speed=1.3, play_audio=play)
        speaker.start()
        self.assertTrue(first.wait(5))
        time.sleep(0.2)
        self.assertEqual(tts.spoken, ["No!"])  # the second "No!" was skipped by the ledger
        speaker.clear()  # Latest Subtitle: fresh start
        tank.push("No!")
        self.assertTrue(second.wait(5), "the line should be speakable again after clear")
        self.assertEqual(tts.spoken, ["No!", "No!"])
        self.assertEqual(len(played), 2)

    def test_failed_tts_does_not_mark_the_line_as_spoken(self):
        class FlakyTTS:
            def __init__(self):
                self.calls = []

            def speak(self, text, play=False, speed=1.0):
                self.calls.append(text)
                if len(self.calls) == 1:
                    raise RuntimeError("tts busy")
                return "/tmp/realtime-vision-fake.wav"

        tank = _ListTank(["Run!", "Run!"])
        tts = FlakyTTS()
        played = []
        done = threading.Event()

        def play(_path):
            played.append(True)
            done.set()

        speaker = Speaker(tts, tank, speed=1.3, play_audio=play)
        speaker.start()
        self.assertTrue(done.wait(5))
        self.assertEqual(tts.calls, ["Run!", "Run!"])  # retry is not treated as a duplicate
        self.assertEqual(played, [True])


class ResetControlTests(unittest.TestCase):
    def test_reset_clears_tank_and_speaker_and_prints_reset_line(self):
        rc = ResetControl()
        tank = TextTank(stable_frames=2, duplicate=0.85)
        tank.feed("Old line.", trusted=True)

        class _Speaker:
            def __init__(self):
                self.cleared = 0

            def clear(self):
                self.cleared += 1
                return 1

        spk = _Speaker()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc.reset()  # pressed before the reader is ready -> pending
            self.assertEqual(spk.cleared, 0)
            rc.attach(tank, spk)  # runs the pending reset at once
        self.assertEqual(spk.cleared, 1)
        self.assertEqual(tank.snapshot()["queue"], [])
        self.assertIn("[reset] old text cleared", out.getvalue())

    def test_reset_wakes_run_loop_wait(self):
        rc = ResetControl()
        tank = TextTank(stable_frames=2, duplicate=0.85)
        speaker = Speaker(FakeTTS(), tank)
        rc.attach(tank, speaker)
        t0 = time.monotonic()
        threading.Timer(0.05, rc.reset).start()
        self.assertTrue(rc.wait(2.0))
        self.assertLess(time.monotonic() - t0, 1.0)
        self.assertFalse(rc.wait(0.01))  # consumed: the next wait sleeps normally


class StdinControlTests(unittest.TestCase):
    """READ toggle: the panel writes 'read on' / 'read off' to the watcher's stdin."""

    def run_control(self, lines, gate_set):
        gate = threading.Event()
        if gate_set:
            gate.set()
        stop = threading.Event()
        old = sys.stdin
        sys.stdin = io.StringIO("".join(line + "\n" for line in lines))
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                _stdin_control(gate, stop)
        finally:
            sys.stdin = old
        return gate, out.getvalue()

    def test_read_off_pauses_and_read_on_resumes(self):
        gate, out = self.run_control(["read off"], gate_set=True)
        self.assertFalse(gate.is_set())
        self.assertIn("[gate] reading paused", out)
        gate, out = self.run_control(["read on"], gate_set=False)
        self.assertTrue(gate.is_set())
        self.assertIn("[gate] reading on", out)

    def test_repeated_command_prints_once(self):
        gate, out = self.run_control(["read off", "read off", "read off"], gate_set=True)
        self.assertFalse(gate.is_set())
        self.assertEqual(out.count("reading paused"), 1)
        gate, out = self.run_control(["read on", "read on"], gate_set=False)
        self.assertTrue(gate.is_set())
        self.assertEqual(out.count("reading on"), 1)

    def test_last_command_wins_and_eof_keeps_state(self):
        gate, _out = self.run_control(["read off", "read on", "read off", "read on"], gate_set=True)
        self.assertTrue(gate.is_set())
        gate, _out = self.run_control([], gate_set=False)  # EOF: paused stays paused
        self.assertFalse(gate.is_set())
        gate, _out = self.run_control(["bogus line"], gate_set=True)  # unknown lines ignored
        self.assertTrue(gate.is_set())

    def test_reset_command_clears_old_text(self):
        class _RC:
            def __init__(self):
                self.calls = 0

            def reset(self):
                self.calls += 1

        rc = _RC()
        gate = threading.Event()
        stop = threading.Event()
        old = sys.stdin
        sys.stdin = io.StringIO("reset\nclear\n")
        try:
            _stdin_control(gate, stop, None, rc)
        finally:
            sys.stdin = old
        self.assertEqual(rc.calls, 2)

    def test_read_off_clears_old_text_and_silences(self):
        class _RC:
            def __init__(self):
                self.calls = 0

            def reset(self):
                self.calls += 1

        rc = _RC()
        gate = threading.Event()
        gate.set()
        stop = threading.Event()
        old = sys.stdin
        sys.stdin = io.StringIO("read off\nread on\n")
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                _stdin_control(gate, stop, None, rc)
        finally:
            sys.stdin = old
        self.assertTrue(gate.is_set())  # last command wins
        self.assertEqual(rc.calls, 1)  # READ off silenced the speaker once; READ on does not
        self.assertIn("reading paused", out.getvalue())
        self.assertIn("reading on", out.getvalue())

    def test_set_read_off_calls_on_pause_only_when_turning_off(self):
        gate = threading.Event()
        calls = []
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            _set_read(gate, True, None, on_pause=lambda: calls.append("off"))
            _set_read(gate, False, None, on_pause=lambda: calls.append("off"))
            _set_read(gate, False, None, on_pause=lambda: calls.append("off"))  # already off: no-op
            _set_read(gate, True, None, on_pause=lambda: calls.append("off"))
        self.assertEqual(calls, ["off"])  # only the on -> off change silences
        self.assertEqual(out.getvalue().count("reading paused"), 1)
        self.assertEqual(out.getvalue().count("reading on"), 2)

    def test_style_command_switches_the_tank_live(self):
        tank = TextTank(style="line", duplicate=0.85, memory_ttl=60)
        sc = StyleControl("line")
        sc.attach(tank)
        gate = threading.Event()
        gate.set()
        stop = threading.Event()
        old = sys.stdin
        sys.stdin = io.StringIO("style line\nstyle stream\nstyle line\nstyle klingon\n")
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                _stdin_control(gate, stop, None, None, sc)
        finally:
            sys.stdin = old
        self.assertEqual(tank.style(), "line")  # last valid style wins
        self.assertEqual(sc.current(), "line")
        self.assertTrue(gate.is_set())  # READ untouched
        text = out.getvalue()
        self.assertNotIn("klingon", text)
        self.assertNotIn("style auto", text)
        self.assertEqual(text.count("[style] subtitle style stream"), 1)
        self.assertEqual(text.count("[style] subtitle style line"), 1)  # the first "style line" is a no-op

    def test_set_read_is_shared_with_the_on_screen_button(self):
        # the floating READ button calls _set_read(not gate) directly; it must print the same
        # [gate] lines once per change (so the panels follow a click on the button)
        gate = threading.Event()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            _set_read(gate, True)
            _set_read(gate, True)  # no change -> no second line
            _set_read(gate, False)
            _set_read(gate, False)
        self.assertFalse(gate.is_set())
        text = out.getvalue()
        self.assertEqual(text.count("reading on"), 1)
        self.assertEqual(text.count("reading paused"), 1)
        self.assertIn("  [gate] reading on", text)
        self.assertIn("  [gate] reading paused", text)


class StyleControlTests(unittest.TestCase):
    """Subtitle style control shared by --style, stdin "style X" and the floating STYLE row."""

    def test_defaults_and_unknown_values(self):
        self.assertEqual(StyleControl().current(), "line")
        self.assertEqual(StyleControl("stream").current(), "stream")
        self.assertEqual(StyleControl("klingon").current(), "line")
        self.assertEqual(StyleControl("auto").current(), "line")  # removed style -> default Line
        sc = StyleControl()
        self.assertFalse(sc.set("klingon"))
        self.assertFalse(sc.set("auto"))
        self.assertEqual(sc.current(), "line")

    def test_switches_attached_tank_and_announces_once(self):
        tank = TextTank(style="line", duplicate=0.85, memory_ttl=60)
        line = "I never thought it would end like this."
        self.assertEqual(tank.feed(line, trusted=True), line)
        sc = StyleControl("line")
        sc.attach(tank)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(sc.set("stream"))
            self.assertFalse(sc.set("stream"))  # same style -> no change, no second line
            self.assertFalse(sc.set("bogus"))
        self.assertEqual(tank.style(), "stream")
        self.assertEqual(sc.current(), "stream")
        self.assertEqual(out.getvalue().count("[style] subtitle style stream"), 1)
        self.assertEqual(tank.queue_size(), 1)  # queued line kept across the switch
        self.assertIsNone(tank.feed(line, trusted=True))  # repeat memory kept: not read twice

    def test_pending_style_before_the_tank_exists(self):
        sc = StyleControl("line")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(sc.set("stream"))  # panel sent it before the models finished loading
        self.assertEqual(sc.current(), "stream")
        tank = TextTank(style=sc.current())
        sc.attach(tank)
        self.assertEqual(tank.style(), "stream")
        self.assertEqual(sc.current(), "stream")

    def test_quiet_switch_does_not_print(self):
        tank = TextTank(style="stream")
        sc = StyleControl("stream")
        sc.attach(tank)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(sc.set("line", announce=False))  # pill already printed its own line
        self.assertEqual(tank.style(), "line")
        self.assertEqual(out.getvalue(), "")


class ColourControlTests(unittest.TestCase):
    """Subtitle colour control shared by --subtitle-color, stdin "color X" / "pick" and the pill."""

    def test_defaults_normalise_and_reject_unknown(self):
        self.assertEqual(ColourControl().current(), "auto")
        self.assertEqual(ColourControl("yellow").current(), "yellow")
        self.assertEqual(ColourControl("#FFe000").current(), "#ffe000")
        self.assertEqual(ColourControl("#abc").current(), "#aabbcc")
        self.assertEqual(ColourControl("klingon").current(), "auto")  # unknown flag -> default Auto
        cc = ColourControl("auto")
        self.assertFalse(cc.set("klingon"))
        self.assertFalse(cc.set("#12"))
        self.assertFalse(cc.set(""))
        self.assertEqual(cc.current(), "auto")

    def test_switches_live_and_announces_once(self):
        cc = ColourControl("auto")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(cc.set("white"))
            self.assertFalse(cc.set("white"))  # same colour -> no change, no second line
            self.assertTrue(cc.set("yellow"))
            self.assertTrue(cc.set("#FFe000"))
            self.assertFalse(cc.set("bogus"))
        self.assertEqual(cc.current(), "#ffe000")
        text = out.getvalue()
        self.assertEqual(text.count("[color] subtitle colour white"), 1)
        self.assertEqual(text.count("[color] subtitle colour yellow"), 1)
        self.assertEqual(text.count("[color] subtitle colour #ffe000"), 1)
        self.assertNotIn("bogus", text)

    def test_quiet_switch_does_not_print(self):
        cc = ColourControl("auto")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(cc.set("yellow", announce=False))  # pill already printed its own line
        self.assertEqual(cc.current(), "yellow")
        self.assertEqual(out.getvalue(), "")

    def test_stdin_color_and_pick_commands(self):
        cc = ColourControl("auto")
        gate = threading.Event()
        gate.set()
        stop = threading.Event()
        old = sys.stdin
        sys.stdin = io.StringIO("color white\ncolor #FFe000\ncolor klingon\npick\n")
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                _stdin_control(gate, stop, None, None, None, cc)
        finally:
            sys.stdin = old
        self.assertEqual(cc.current(), "#ffe000")  # last valid colour wins
        self.assertTrue(cc.pick_request.is_set())  # "pick" asks the pill for the eyedropper
        self.assertTrue(gate.is_set())  # READ untouched
        text = out.getvalue()
        self.assertNotIn("klingon", text)
        self.assertEqual(text.count("[color] subtitle colour white"), 1)
        self.assertEqual(text.count("[color] subtitle colour #ffe000"), 1)


class GraceWaitTests(unittest.TestCase):
    """--start-delay: the watcher waits before its first OCR read (time to switch to the video)."""

    def test_waits_the_remaining_time_then_returns_true(self):
        t0 = time.monotonic()
        ok = _grace_wait(0.3, t0, threading.Event())
        elapsed = time.monotonic() - t0
        self.assertTrue(ok)
        self.assertGreaterEqual(elapsed, 0.28)
        self.assertLess(elapsed, 1.5)

    def test_model_loading_time_counts_towards_the_grace_period(self):
        # started_at was 10 s ago: nothing left to wait, returns immediately
        t0 = time.monotonic()
        self.assertTrue(_grace_wait(10.0, t0 - 10.0, threading.Event()))
        self.assertLess(time.monotonic() - t0, 0.1)

    def test_stop_during_the_wait_returns_false(self):
        ev = threading.Event()
        threading.Timer(0.1, ev.set).start()
        t0 = time.monotonic()
        self.assertFalse(_grace_wait(5.0, t0, ev))
        self.assertLess(time.monotonic() - t0, 1.0)

    def test_already_stopped_returns_false(self):
        ev = threading.Event()
        ev.set()
        self.assertFalse(_grace_wait(5.0, time.monotonic(), ev))


if __name__ == "__main__":
    unittest.main()
