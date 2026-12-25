#!/usr/bin/env python3
"""Realtime loop: grab the region -> OCR -> print, and optionally speak from a text tank.

Modes:
    --frame              persistent watcher rectangle on screen: drag to move, handles to resize,
                         capture follows the rectangle live (best for video subtitles)
    --select             pick the rectangle once at startup
    --region X,Y,W,H     set the rectangle by hand (or reuse region.json)
    --translate          English OCR text -> Burmese with VoxNexus-MT-0.6B right before TTS.
                         The tank always holds the English OCR text; each line is translated
                         once, when it is taken for synthesis (logged as "  [my] <burmese>").

Examples:
    python watch.py --engine burmese --speak --frame
    python watch.py --engine burmese --speak --frame --display 2
    python watch.py --engine burmese --speak --select
    python watch.py --engine burmese --region 212,-557,608,207 --count 5 --show-all
    python watch.py --engine vision --lang en-US --speak --frame --translate
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import os
import queue
import re
import signal
import sys
import threading
import time
from datetime import datetime

from PIL import Image

import backends
import capture
from spoken_style import spoken_style  # listening style for Burmese TTS (သည်။ -> ပါတယ်။ / တယ်။)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def fit_region_to_monitors(region, monitors, margin: int = 48):
    """Keep a saved rectangle if it is usable on some monitor; nudge it fully inside that monitor.

    Returns None when the rectangle is completely off every display.
    """
    x, y, w, h = (int(v) for v in region)
    best, best_area = None, 0
    for m in monitors:
        ix = min(x + w, m["left"] + m["width"]) - max(x, m["left"])
        iy = min(y + h, m["top"] + m["height"]) - max(y, m["top"])
        if ix >= margin and iy >= margin and ix * iy > best_area:
            best, best_area = m, ix * iy
    if best is None:
        return None
    w = min(w, best["width"])
    h = min(h, best["height"])
    nx = min(max(x, best["left"]), best["left"] + best["width"] - w)
    ny = min(max(y, best["top"]), best["top"] + best["height"] - h)
    return nx, ny, w, h


def monitor_under_mouse(sct, mouse_location=None) -> tuple[int, dict]:
    """Return (mss_index, monitor) of the display under the mouse cursor (fallback: main display)."""
    monitors = sct.monitors[1:]  # index 0 is the union of all displays
    main_height = sct.monitors[1]["height"]
    try:
        if mouse_location is None:
            mouse_location = backends.overlay().mouse_location
        loc = mouse_location()  # Cocoa bottom-left global coordinates (None when unknown)
        if loc is not None:
            mx, my = float(loc[0]), main_height - float(loc[1])  # Cocoa bottom-left -> mss top-left
            for idx, cand in enumerate(monitors, start=1):
                if cand["left"] <= mx < cand["left"] + cand["width"] and cand["top"] <= my < cand["top"] + cand["height"]:
                    return idx, cand
    except Exception:
        pass
    return 1, monitors[0]


def _accepts_stop_event(fn) -> bool:
    """True when a play_audio callback takes a stop_event keyword (stoppable playback)."""
    try:
        return "stop_event" in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False


def _afplay(path, stop: threading.Event) -> None:
    """Default playback (macOS: afplay), stoppable through `stop` (the "Latest Subtitle" button)."""
    backends.audio().afplay(path, stop)


_LEDGER_WORD = re.compile(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?|[\u1000-\u1049\u104c-\u109f]+")


def _ledger_compact(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


class UsedTextLedger:
    """Used-text ledger (the "used text tank"): the last few lines already handed to TTS.

    The text tank decides what to queue from OCR frames; word-by-word captions can still
    hand the same word to the speaker twice when one OCR frame misreads a character in the
    overlap, or when a word is flushed while the next frame repeats it. Before a line is
    translated and synthesized the speaker checks it here (secondary step):
      - already spoken (same text, or only a piece of a line just spoken) -> skip
      - starts with words that were just spoken (overlap) -> speak only the new tail
    Only the last `maxlen` lines and `ttl` seconds count, so a deliberate repeat later in
    the video is still spoken. "Latest Subtitle" (Speaker.clear) wipes the ledger.
    """

    def __init__(self, maxlen: int = 10, ttl: float = 8.0, short_ttl: float = 2.0, clock=time.monotonic):
        self.maxlen = max(1, int(maxlen))
        self.ttl = max(0.0, float(ttl))
        # short single words ("we", "no", "so") are only treated as repeats when they come
        # right after being spoken; later on they are usually a new, legitimate word
        self.short_ttl = max(0.0, float(short_ttl))
        self._clock = clock
        self._entries: list[dict] = []

    def __len__(self) -> int:
        return len(self._entries)

    def texts(self) -> list[str]:
        return [entry["text"] for entry in self._entries]

    def clear(self) -> None:
        self._entries.clear()

    def _expire(self, now: float) -> None:
        if self.ttl <= 0:
            return
        cutoff = now - self.ttl
        self._entries = [entry for entry in self._entries if entry["time"] >= cutoff]

    @staticmethod
    def _tokens(text: str) -> list[str]:
        return [m.group(0).lower() for m in _LEDGER_WORD.finditer(text)]

    def check(self, text: str) -> tuple[str, str]:
        """Secondary pre-TTS check. Returns ("ok", text) / ("skip", "") / ("trim", tail)."""
        now = self._clock()
        self._expire(now)
        current = text.strip()
        trimmed = False
        for _ in range(3):  # a trimmed tail can itself be a repeat -> check it again
            action, result = self._check_once(current, now)
            if action == "trim":
                trimmed = True
                current = result
                continue
            if action == "skip":
                return "skip", ""
            return ("trim" if trimmed else "ok"), current
        return ("trim" if trimmed else "ok"), current

    def _check_once(self, text: str, now: float) -> tuple[str, str]:
        key = normalize(text)
        if not key:
            return "skip", ""
        compact_text = _ledger_compact(text)
        spans = list(_LEDGER_WORD.finditer(text))
        tokens = [m.group(0).lower() for m in spans]
        # a short single word ("we", "no", "so") is only a duplicate when it was just spoken
        short_new = len(tokens) <= 1 and len(compact_text) <= 3
        for entry in reversed(self._entries):
            fresh = now - entry["time"] <= self.short_ttl
            if key == entry["key"] or (compact_text and compact_text == entry["compact"]):
                if not short_new or fresh:
                    return "skip", ""
            etoks = entry["tokens"]
            if tokens and len(tokens) <= len(etoks) and tokens == etoks[-len(tokens):]:
                if not short_new or fresh:
                    return "skip", ""  # only a piece of a line just spoken
            if len(compact_text) >= 4 and compact_text in entry["compact"]:
                return "skip", ""
        # not a duplicate: drop the leading words that were just spoken (OCR overlap)
        if len(tokens) >= 2:
            for entry in reversed(self._entries):
                fresh = now - entry["time"] <= self.short_ttl
                etoks = entry["tokens"]
                if not etoks:
                    continue
                for k in range(min(len(tokens), len(etoks)), 0, -1):
                    if k < len(tokens) and tokens[:k] == etoks[-k:]:
                        if k == 1 and len(tokens[0]) <= 3 and not fresh:
                            continue  # common short word from an older line: speak it
                        rest = text[spans[k].start():].strip()
                        if _LEDGER_WORD.search(rest):
                            return "trim", rest
                        return "skip", ""
        return "ok", text.strip()

    def add(self, text: str) -> dict:
        """Remember a line as spoken (call when it is accepted, before TTS). Returns the entry."""
        now = self._clock()
        self._expire(now)
        entry = {
            "text": text.strip(),
            "key": normalize(text),
            "compact": _ledger_compact(text),
            "tokens": self._tokens(text),
            "time": now,
        }
        self._entries.append(entry)
        if len(self._entries) > self.maxlen:
            del self._entries[: len(self._entries) - self.maxlen]
        return entry

    def discard(self, entry: dict | None) -> None:
        """Forget an entry again (translation / TTS failed, or the line was cleared)."""
        for index in range(len(self._entries) - 1, -1, -1):
            if self._entries[index] is entry:
                del self._entries[index]
                return


class Speaker:
    """Two-stage consumer for the text tank (runs in its own threads).

    synth thread : pops the next unspoken line from the tank, optionally translates it
                   (English tank line -> Burmese for TTS, right here, once per queued
                   line) and renders it to a WAV — runs while the previous line is still
                   being played, so the tank is drained continuously and audio does not
                   stutter
    play thread  : plays finished WAVs one after another with afplay (FIFO)

    The tank always holds the original OCR text (English in English mode), so its
    stability / duplicate rules run on the OCR source, not on a translation that can
    differ slightly every time it is asked. Translation happens exactly once per line
    that actually gets spoken.

    Meanwhile the watcher/OCR loop keeps filling the tank, so capture, OCR,
    synthesis and playback all overlap. clear() (the "Latest Subtitle" button) drops
    everything old: queued WAVs, the line playing now, and lines still being translated
    or synthesized (the tank epoch is bumped so they are thrown away, not spoken).

    `gate` is the READ gate (threading.Event, set = reading on). While it is closed the
    synth thread waits and never starts a new line, so READ off means silence even if
    something was left in the tank; READ off also calls clear() (see _set_read) to cut
    off the line playing right now.
    """

    def __init__(self, tts, tank, speed: float = 1.0, play_audio=None, translate=None,
                 ledger_size: int = 10, ledger_ttl: float = 8.0, gate=None):
        self.tts = tts
        self.tank = tank
        self.speed = speed
        self._gate = gate  # READ gate: while cleared the speaker stays silent (None = always on)
        self._play_audio = play_audio
        self._translate = translate  # callable(text) -> text for TTS; None = speak the tank text as is
        self._translate_fails = 0
        self.ledger = UsedTextLedger(maxlen=ledger_size, ttl=ledger_ttl)  # used-text tank (spoken lines)
        self._ready: queue.Queue = queue.Queue()
        self.synth_text = ""  # last line taken from the tank (being synthesized / about to play)
        self.play_text = ""  # last line started on the speakers
        self._lock = threading.Lock()  # guards the ready queue + current playback against the tank epoch
        self._play_stop: threading.Event | None = None  # set by clear(): stops the line playing now
        self._playing = False
        self._play_takes_stop = play_audio is not None and _accepts_stop_event(play_audio)
        self._synth_thread = threading.Thread(target=self._synth_loop, name="tts-synth", daemon=True)
        self._play_thread = threading.Thread(target=self._play_loop, name="tts-play", daemon=True)

    def start(self) -> None:
        self._synth_thread.start()
        self._play_thread.start()

    @staticmethod
    def _unlink(path) -> None:
        try:
            os.unlink(path)
        except OSError:
            pass

    def clear(self) -> int:
        """Drop old text in the speaker: waiting WAVs + the line playing right now.

        Also bumps the tank epoch (tank.clear()) so a line still being translated or
        synthesized is thrown away instead of spoken. Returns how many lines were
        dropped (waiting WAVs + the one that was playing).
        """
        self.tank.clear()
        with self._lock:
            playing = 1 if self._playing else 0
            if self._play_stop is not None:
                self._play_stop.set()
            self.ledger.clear()  # fresh start: a line spoken before Latest Subtitle may be spoken again
            self.synth_text = ""
            self.play_text = ""
            stale = []
            while True:
                try:
                    stale.append(self._ready.get_nowait())
                except queue.Empty:
                    break
        for _text, _spoken, path, _gen in stale:
            self._unlink(path)
        return len(stale) + playing

    def _speech_text(self, text: str) -> str:
        """Tank line -> the text TTS should say (translated if a translator is set)."""
        if self._translate is None:
            return text
        try:
            spoken = self._translate(text).strip()
            self._translate_fails = 0
        except Exception as exc:  # TranslationError: keep reading, fall back to the original text
            self._translate_fails += 1
            print(f"  [my] translation failed: {exc}", flush=True)
            if self._translate_fails >= 3:
                self._translate = None
                print("translate: OFF (repeated failures)", flush=True)
            return text
        if not spoken:
            return text
        spoken = spoken_style(spoken)  # spoken Burmese: "သည်။" -> "ပါတယ်။" right before TTS
        if spoken != text.strip():
            # one line for the panel: lines of a 2-line subtitle joined with " / "
            print("  [my] " + " / ".join(line.strip() for line in spoken.splitlines() if line.strip()), flush=True)
        return spoken

    def _synth_loop(self) -> None:
        while True:
            if self._gate is not None:
                # READ is off: stay silent, do not even take a line out of the tank
                while not self._gate.wait(0.05):
                    pass
            text = self.tank.take()
            gen = self.tank.taken_epoch  # epoch of the line that was popped (set under the tank lock)
            skipped = False
            trimmed_from = ""
            entry = None
            with self._lock:
                if gen != self.tank.epoch():
                    continue  # cleared while this line was waiting: drop the old text
                if self._gate is not None and not self._gate.is_set():
                    continue  # READ was switched off: never speak text read before the pause
                action, say = self.ledger.check(text)  # used-text tank: secondary pre-TTS check
                if action == "skip":
                    skipped = True
                else:
                    if action == "trim":
                        trimmed_from = text
                        text = say
                    entry = self.ledger.add(text)  # mark as spoken at accept (before translation/TTS)
                    self.synth_text = text
            if skipped:
                print(f"  [dup] skipped: {text}", flush=True)
                continue
            if trimmed_from:
                print(f"  [dup] trimmed: {trimmed_from} -> {text}", flush=True)
            spoken = self._speech_text(text)
            if gen != self.tank.epoch():
                with self._lock:
                    self.ledger.discard(entry)
                continue  # cleared while translating: drop the old text
            print(f"  .. synth: {spoken}  (tank {self.tank.queue_size()})", flush=True)
            try:
                path = self.tts.speak(spoken, play=False, speed=self.speed)
            except Exception as exc:  # keep the loop alive on TTS errors
                print(f"tts error: {exc}", file=sys.stderr, flush=True)
                with self._lock:
                    self.ledger.discard(entry)  # not spoken: do not count it as used text
                continue
            with self._lock:
                stale = gen != self.tank.epoch()
                if not stale:
                    self._ready.put((text, spoken, path, gen))
                else:
                    self.ledger.discard(entry)
            if stale:  # cleared while synthesizing: never speak the old line
                self._unlink(path)

    def _play_loop(self) -> None:
        while True:
            text, spoken, path, gen = self._ready.get()
            stop = threading.Event()
            with self._lock:
                stale = gen != self.tank.epoch()
                if not stale:
                    self._playing = True
                    self._play_stop = stop
                    self.play_text = text
            if stale:  # cleared while it was waiting to play: drop it, do not speak
                self._unlink(path)
                continue
            print(f"  >> speak: {spoken}", flush=True)
            try:
                if self._play_audio is not None:
                    if self._play_takes_stop:
                        self._play_audio(path, stop_event=stop)
                    else:
                        self._play_audio(path)
                else:
                    _afplay(path, stop)
            except Exception as exc:
                print(f"audio error: {exc}", file=sys.stderr, flush=True)
            finally:
                with self._lock:
                    if self._play_stop is stop:
                        self._play_stop = None
                    self._playing = False
                self._unlink(path)


class ResetControl:
    """"Latest Subtitle" button: wipe old / misread text so upcoming subtitles start fresh.

    Clears the text tank (queued lines, held tail, repeat memory) and the speaker (WAVs
    waiting to play + the line that is playing right now). It can be pressed before the
    reader is ready (models still loading): the reset then runs as soon as it attaches.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._tank = None
        self._speaker = None
        self._attached = False
        self._pending = False
        self._wake = threading.Event()  # wakes run_loop's sleep so idle timing resets

    def attach(self, tank, speaker) -> None:
        with self._lock:
            self._tank, self._speaker, self._attached = tank, speaker, True
            pending, self._pending = self._pending, False
        if pending:
            self.reset()

    def reset(self) -> int:
        """Drop old text; prints one [reset] line for the panels. Returns lines dropped."""
        with self._lock:
            if not self._attached:
                self._pending = True
                print("  [reset] old text will be cleared as soon as the reader is ready", flush=True)
                return 0
            tank, speaker = self._tank, self._speaker
        queued = tank.clear() if tank is not None else 0
        speaking = speaker.clear() if speaker is not None else 0
        self._wake.set()
        print(f"  [reset] old text cleared (queued {queued}, speaking {speaking})", flush=True)
        return queued + speaking

    def wait(self, seconds: float) -> bool:
        """Sleep up to `seconds`; True (and consumes it) when a reset was pressed meanwhile."""
        if self._wake.wait(seconds):
            self._wake.clear()
            return True
        return False


class StyleControl:
    """Subtitle style (completion policy): "line" | "stream" — switched live.

    Shared by the panel over stdin ("style line"), the floating STYLE row and the startup
    --style flag. Switching calls TextTank.set_style(): the queue and the repeat memory are
    kept, only the held pending text is dropped, so no line is read twice and no restart is
    needed. The watcher prints "[style] subtitle style <x>" once per real change.
    """

    def __init__(self, initial: str = "line"):
        from text_tank import STYLES

        self._lock = threading.Lock()
        self._tank = None
        self._style = initial if initial in STYLES else "line"

    def attach(self, tank) -> None:
        with self._lock:
            self._tank = tank
            if tank is not None:
                self._style = tank.style()

    def current(self) -> str:
        with self._lock:
            return self._style

    def set(self, style: str, announce: bool = True) -> bool:
        """Switch the subtitle style live. Returns True when it changed."""
        from text_tank import STYLES

        style = str(style or "").strip().lower()
        if style not in STYLES:
            return False
        with self._lock:
            tank = self._tank
            if tank is not None:
                changed = tank.set_style(style)
            else:
                changed = style != self._style
            self._style = style
        if changed and announce:
            print(f"  [style] subtitle style {style}\n", flush=True)
        return changed


class ColourControl:
    """Subtitle colour of the Burmese OCR glyph mask: "auto" | "white" | "yellow" | "#rrggbb".

    Shared by the panel over stdin ("color yellow" / "color #ffe000"), the floating COLOUR row,
    the screen eyedropper ("pick" on stdin / GET on the pill -> NSColorSampler loupe) and the
    startup --subtitle-color flag. Switching is live: the next OCR frame uses the new glyph
    mask; the tank queue, repeat memory and READ state are kept, no restart. The watcher prints
    "[color] subtitle colour <x>" once per real change so the control panels save radio.json.
    """

    def __init__(self, initial: str = "auto"):
        from panel_core import normalize_colour

        self._lock = threading.Lock()
        self._colour = normalize_colour(initial)
        self.pick_request = threading.Event()  # set by stdin "pick": the pill opens the eyedropper

    def current(self) -> str:
        with self._lock:
            return self._colour

    def set(self, colour: str, announce: bool = True) -> bool:
        """Switch the subtitle colour live. Returns True when it changed (invalid -> ignored)."""
        from panel_core import is_colour, normalize_colour

        raw = str(colour or "").strip().lower()
        if not is_colour(raw):
            return False
        colour = normalize_colour(raw)
        with self._lock:
            changed = colour != self._colour
            self._colour = colour
        if changed and announce:
            print(f"  [color] subtitle colour {colour}\n", flush=True)
        return changed

    def request_pick(self) -> None:
        """Ask the floating pill to open the screen eyedropper (main thread polls pick_request)."""
        self.pick_request.set()


def _set_read(read_gate: threading.Event, on: bool, lock: threading.Lock | None = None,
              on_pause=None) -> None:
    """Open/close the read gate; prints the [gate] line once per state change.

    Used by the stdin control (panel: "read on" / "read off") and by the on-screen READ button.
    Turning READ off also calls `on_pause` (the watcher passes ResetControl.reset): READ off
    must mean silence at once — queued / held text is dropped and the line playing now is cut
    off, instead of the tank draining its old lines while OCR is paused.
    """
    def apply():
        if on:
            if not read_gate.is_set():
                read_gate.set()
                print("  [gate] reading on\n", flush=True)
        else:
            if read_gate.is_set():
                read_gate.clear()
                print("  [gate] reading paused\n", flush=True)
                if on_pause is not None:
                    on_pause()

    if lock is not None:
        with lock:
            apply()
    else:
        apply()


def _stdin_control(read_gate: threading.Event, stop_event: threading.Event,
                   lock: threading.Lock | None = None, reset_control: ResetControl | None = None,
                   style_control: StyleControl | None = None,
                   colour_control: ColourControl | None = None) -> None:
    """Control the watcher from the panel over stdin: "read on" / "read off" / "reset" / "style X" /
    "color X" / "pick".

    "reset" is the "Latest Subtitle" button: drop old / misread text and start fresh.
    "read off" pauses reading and silences the speaker (same clear as "reset").
    "style line|stream" switches the subtitle style live (no restart, READ unchanged).
    "color auto|white|yellow|#rrggbb" switches the subtitle colour live (Burmese OCR glyph mask).
    "pick" opens the screen eyedropper (NSColorSampler loupe) in the floating pill; the picked
    colour comes back as a "[color] subtitle colour #rrggbb" line.
    The watcher never reads stdin for anything else, so a line-based protocol is safe. Runs in a
    daemon thread; on EOF (panel gone / stdin closed) it simply ends and the gate keeps its state.
    """
    stream = sys.stdin
    if stream is None:
        return
    try:
        for raw in stream:
            if stop_event.is_set():
                break
            cmd = raw.strip().lower()
            if cmd == "read on":
                _set_read(read_gate, True, lock)
            elif cmd == "read off":
                _set_read(read_gate, False, lock,
                          on_pause=reset_control.reset if reset_control is not None else None)
            elif cmd in ("reset", "clear") and reset_control is not None:
                reset_control.reset()
            elif cmd.startswith("style ") and style_control is not None:
                style_control.set(cmd[len("style "):].strip())
            elif cmd.startswith("color ") and colour_control is not None:
                colour_control.set(cmd[len("color "):].strip())
            elif cmd == "pick" and colour_control is not None:
                colour_control.request_pick()
    except Exception:
        pass


def _grace_wait(seconds: float, started_at: float, stop_event: threading.Event) -> bool:
    """Wait until `seconds` have passed since the watcher started (time to switch back to the video).

    The models are loaded first, so the wait is what is left of `seconds` after loading. Prints a
    countdown line every second for the control panel ("  [delay] 9 s until reading starts").
    Returns False when a stop was requested during the wait (run_loop then exits without reading).
    """
    remaining = seconds - (time.monotonic() - started_at)
    if remaining <= 0.05:
        return True
    print(f"  [delay] {math.ceil(remaining)} s until reading starts — switch to your video\n", flush=True)
    while remaining > 0.05:
        if stop_event.wait(min(1.0, remaining)):
            return False
        remaining = seconds - (time.monotonic() - started_at)
        if remaining > 0.05:
            print(f"  [delay] {math.ceil(remaining)} s until reading starts\n", flush=True)
    if stop_event.is_set():
        return False
    print("  [delay] reading now\n", flush=True)
    return True


def run_loop(args, get_region, stop_event: threading.Event, read_gate: threading.Event | None = None,
             reset_control: ResetControl | None = None,
             style_control: StyleControl | None = None,
             colour_control: ColourControl | None = None) -> None:
    started_at = time.monotonic()  # the legacy grace period (--start-delay) is measured from here
    with capture.new_session() as sct:
        burmese_engine = None
        english_engine = None
        if args.engine == "burmese":
            import ocr_burmese

            burmese_engine = ocr_burmese.BurVisionOCR()
        else:
            english_engine = backends.ocr_english()  # Apple Vision on macOS (see docs/PLATFORMS.md)

        translator = None
        translate_error = ""
        if args.translate:
            if not args.speak:
                translate_error = "needs --speak (translation runs right before TTS)"
            else:
                import translator as translator_mod

                translator = translator_mod.VoxNexusTranslator(
                    model=args.translate_model or None, threads=args.translate_threads or None)
                try:
                    translator.start()  # load the model while the first frames are captured
                except translator_mod.TranslationError as exc:
                    translate_error = str(exc)
                    translator = None

        tank = None
        speaker = None
        if style_control is None:
            style_control = StyleControl(getattr(args, "style", "line"))
        if colour_control is None:
            colour_control = ColourControl(getattr(args, "subtitle_color", "auto"))
        if args.speak:
            import tts_nara
            from text_tank import TextTank

            tank = TextTank(stable_frames=args.stable, duplicate=args.similar,
                            style=style_control.current(), frame_interval=args.interval)
            speaker = Speaker(
                tts_nara.NaraTTS(threads=args.tts_threads),
                tank,
                speed=args.speed,
                play_audio=tts_nara.play_audio,
                translate=translator.translate_lines if translator is not None else None,
                gate=read_gate,  # READ off = silence: the speaker waits while the gate is closed
            )
            speaker.start()
        style_control.attach(tank)
        if reset_control is not None:
            reset_control.attach(tank, speaker)  # "Latest Subtitle" can be pressed even before this
        print(f"  [style] subtitle style {style_control.current()}\n", flush=True)
        print(f"  [color] subtitle colour {colour_control.current()}\n", flush=True)

        region = get_region()
        print(
            f"watching: x={region[0]} y={region[1]} w={region[2]} h={region[3]}  |  "
            f"interval: {args.interval:g}s  |  engine: {args.engine}  |  "
            f"speak: {'on' if tank else 'off'}  |  speed: {args.speed:g}  |  Ctrl+C to stop\n",
            flush=True,
        )
        if args.translate:
            if translator is not None:
                print(f"translate: English -> Burmese at TTS with VoxNexus-MT ({translator.model.name})\n", flush=True)
            else:
                print(f"translate: OFF ({translate_error})\n", flush=True)

        # Legacy grace period (--start-delay): wait before the first OCR read. The control panels
        # no longer use it — they start the watcher paused (--start-paused) and the READ toggle
        # opens the read gate below.
        if args.start_delay > 0 and not _grace_wait(args.start_delay, started_at, stop_event):
            if translator is not None:
                translator.close()
            return
        if read_gate is not None and not read_gate.is_set():
            print("  [gate] reading paused\n", flush=True)

        last_key: str | None = None
        last_tank_key = None  # last printed [tank] snapshot (for the control panel's tank list)
        frames = 0
        next_t = time.monotonic()
        last_new = time.monotonic()  # last time a new (different) subtitle text was seen
        slow = False  # idle mode: no new text for a while -> OCR less often to save CPU
        while not stop_event.is_set() and (args.count == 0 or frames < args.count):
            if backends.parent_gone():  # parent (control panel) is gone: never linger as an orphan
                stop_event.set()
                break
            if read_gate is not None and not read_gate.is_set():
                # READ toggle is off: wait here without capturing/OCRing until it is switched on
                while not stop_event.is_set() and not read_gate.is_set():
                    if backends.parent_gone():
                        stop_event.set()
                        break
                    read_gate.wait(0.1)
                if stop_event.is_set():
                    break
                last_new = time.monotonic()
                slow = False
                next_t = time.monotonic()
            x, y, w, h = get_region()
            rect = {"left": x, "top": y, "width": w, "height": h}

            shot = sct.grab(rect)
            img = Image.frombytes("RGB", shot.size, shot.rgb)
            score_note = ""
            if burmese_engine is not None:
                lines = [
                    l for l in burmese_engine.recognize_lines(img, colour=colour_control.current())
                    if l.score >= args.min_score
                ]
                text = "\n".join(l.text for l in lines)
                if lines:
                    score_note = "  | scores " + " ".join(f"{l.score:.2f}" for l in lines)
            else:
                lines = english_engine.recognize(img, languages=args.lang, fast=args.fast, min_confidence=args.min_conf)
                text = english_engine.lines_to_text(lines)
            key = normalize(text)
            frames += 1
            is_new = bool(key) and key != last_key

            if args.show_all or key != last_key:
                stamp = datetime.now().strftime("%H:%M:%S")
                print(f"[{stamp}] {text if text else '(no text)'}{score_note}\n", flush=True)
                last_key = key

            if tank is not None and read_gate is not None and not read_gate.is_set():
                continue  # READ was switched off while this frame was captured: never queue it
            if tank is not None:
                # The tank always gets the ORIGINAL OCR text (English in English mode): its
                # stability / duplicate rules must run on the source, not on a translation
                # that may differ slightly on every call. Translation happens once per
                # queued line in Speaker._speech_text(), right before TTS synthesis.
                # Vision (English) text is trusted like MT text: keep '$20', 'C#', '[music]'.
                queued = tank.feed(
                    text,
                    scores=[l.score for l in lines] if burmese_engine is not None else None,
                    trusted=burmese_engine is None,
                )
                if queued:
                    print(f"  -> tank: {queued}  (queue {tank.queue_size()})\n", flush=True)
                # full tank state for the control panel (printed only when it changes)
                state = tank.snapshot()
                state["synth"] = speaker.synth_text
                state["play"] = speaker.play_text
                state_key = (
                    state["pending"], state["stable"], tuple(state["queue"]),
                    state["synth"], state["play"], tuple(state["spoken"]),
                )
                if state_key != last_tank_key:
                    last_tank_key = state_key
                    print("  [tank] " + json.dumps(state, ensure_ascii=False), flush=True)

            if is_new:
                last_new = time.monotonic()
            idle = args.idle_interval > 0 and (time.monotonic() - last_new) >= args.idle_after
            if idle != slow:
                slow = idle
                if slow:
                    print(
                        f"  [idle] no new subtitle for {args.idle_after:g}s -> OCR every {args.idle_interval:g}s "
                        "until text returns\n",
                        flush=True,
                    )
                else:
                    print(f"  [active] subtitle found -> OCR every {args.interval:g}s\n", flush=True)

            interval = args.idle_interval if slow else args.interval
            next_t += interval
            delay = next_t - time.monotonic()
            if delay > 0:
                if reset_control is not None and reset_control.wait(delay):
                    # "Latest Subtitle" pressed: read the upcoming subtitle at the normal rate again
                    last_new = time.monotonic()
                    slow = False
                    last_key = None
                    next_t = time.monotonic()
            else:
                next_t = time.monotonic()

        if translator is not None:
            translator.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Realtime screen OCR loop (capture -> OCR -> print/speak).")
    parser.add_argument("--frame", action="store_true",
                        help="keep a draggable/resizable watcher rectangle on screen; capture follows it")
    parser.add_argument("--select", action="store_true", help="pick the rectangle once at startup")
    parser.add_argument("--display", type=int, default=0,
                        help="display to place the frame on: 0 = display under the mouse cursor (default), "
                             "1 = main, 2 = second monitor; the frame can be dragged to any monitor afterwards")
    parser.add_argument("--region", type=capture.parse_region, metavar="X,Y,W,H", help="rectangle in screen pixels")
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between OCR runs (default 1)")
    parser.add_argument("--idle-after", type=float, default=10.0,
                        help="seconds without new subtitle text before OCR slows down (default 10)")
    parser.add_argument("--idle-interval", type=float, default=2.0,
                        help="slow OCR interval while no new text appears (default 2.0; 0 disables idle mode)")
    parser.add_argument("--lang", action="append", help="recognition language, e.g. en-US (repeatable)")
    parser.add_argument("--engine", choices=("vision", "burmese"), default="vision",
                        help="vision = Apple Vision (no Burmese); burmese = BurVision-Lite PP-OCRv6")
    parser.add_argument("--fast", action="store_true", help="use the fast (less accurate) Vision model")
    parser.add_argument("--min-conf", type=float, default=0.3, help="drop Vision lines below this confidence")
    parser.add_argument("--min-score", type=float, default=0.5, help="drop BurVision lines below this score")
    parser.add_argument("--speak", action="store_true", help="speak queued text with Nara Mini v1 (shoon voice)")
    parser.add_argument("--translate", action="store_true",
                        help="translate each queued line to Burmese with VoxNexus-MT-0.6B right before TTS "
                             "(English OCR mode; the tank keeps the English text, the [my] line is what is spoken)")
    parser.add_argument("--translate-model", help="VoxNexus GGUF path "
                        "(default: models/voxnexus-mt/VoxNexus-MT-0.6B-Q4_0.gguf)")
    parser.add_argument("--translate-threads", type=int, default=0,
                        help="threads for the translator engine (default 0 = automatic)")
    parser.add_argument("--tts-threads", type=int, default=4, help="ONNX CPU threads for TTS")
    parser.add_argument("--speed", type=float, default=1.3,
                        help="TTS speech speed factor: 1.0 normal, 1.3 = 30%% faster, 1.5 = 50%% faster (default 1.3)")
    parser.add_argument("--stable", type=int, default=2,
                        help="frames a subtitle must stay unchanged before it is queued (default 2)")
    parser.add_argument("--similar", type=float, default=0.85,
                        help="treat a queued line as a repeat if similarity is at least this (default 0.85)")
    parser.add_argument("--style", choices=("line", "stream"), default="line",
                        help="subtitle style: line = full-line subtitles (default; movie / SRT / Telegram / "
                             "creator captions, whole frame = one subtitle), stream = Phrase mode (rolling "
                             "YouTube captions collected into sentences and cut at punctuation); can be "
                             "switched live with stdin 'style X' or the floating STYLE row")
    parser.add_argument("--subtitle-color", default="auto",
                        help="subtitle colour the Burmese OCR reads: auto = white + yellow/gold glyphs "
                             "(default), white, yellow, or #rrggbb picked from the screen; can be switched "
                             "live with stdin 'color X' / 'pick' or the floating COLOUR row")
    parser.add_argument("--start-delay", type=float, default=0.0,
                        help="legacy: seconds to wait after startup before the first OCR read (the frame is "
                             "shown at once; the control panels use --start-paused instead; default 0)")
    parser.add_argument("--start-paused", action="store_true",
                        help="start with reading paused: the frame is shown at once, OCR waits until the "
                             "panel sends 'read on' on stdin (READ toggle)")
    parser.add_argument("--show-all", action="store_true", help="print every frame, not only when text changes")
    parser.add_argument("--count", type=int, default=0, help="stop after N frames, 0 = until Ctrl+C")
    args = parser.parse_args(argv)

    if args.interval <= 0:
        raise SystemExit("--interval must be greater than 0")
    if args.idle_interval < 0 or args.idle_after < 0:
        raise SystemExit("--idle-interval and --idle-after must not be negative")
    if args.start_delay < 0:
        raise SystemExit("--start-delay must not be negative")
    if args.idle_interval and args.idle_interval < args.interval:
        args.idle_interval = args.interval

    stop_event = threading.Event()
    read_gate = threading.Event()  # set = reading on; cleared by --start-paused / "read off"
    if not args.start_paused:
        read_gate.set()
    gate_lock = threading.Lock()
    reset_control = ResetControl()  # "Latest Subtitle" button / stdin "reset": drop old text
    style_control = StyleControl(args.style)  # subtitle style: --style / stdin "style X" / pill row
    colour_control = ColourControl(args.subtitle_color)  # subtitle colour: --subtitle-color / "color X" / pill
    if sys.stdin is not None:
        threading.Thread(target=_stdin_control,
                         args=(read_gate, stop_event, gate_lock, reset_control, style_control, colour_control),
                         name="stdin-control", daemon=True).start()

    def _toggle_read():
        """On-screen READ button click: flip the gate (same effect as stdin "read on"/"read off")."""
        with gate_lock:
            _set_read(read_gate, not read_gate.is_set(), on_pause=reset_control.reset)

    if args.frame:
        overlay = backends.overlay()
        overlay.prepare()  # macOS: link AppKit before the loop starts
        WatcherFrame = overlay.frame_class()

        with capture.new_session() as sct:
            monitors = sct.monitors[1:]  # index 0 is the union of all displays
            main_height = sct.monitors[1]["height"]
            if 1 <= args.display < len(sct.monitors):
                monitor = monitors[args.display - 1]
            else:
                # auto: start the frame on the display under the mouse cursor
                _, monitor = monitor_under_mouse(sct)

        # keep the saved rectangle wherever it is (any monitor); only reset when it is off-screen
        initial = capture.load_region()
        if initial is not None:
            fitted = fit_region_to_monitors(initial, monitors)
            if fitted != initial:
                initial = fitted
                if fitted is not None:
                    capture.save_region(fitted)

        watcher = WatcherFrame(
            monitor,
            main_height,
            initial=initial,
            on_change=capture.save_region,
            toggle_pos=capture.load_toggle_pos(),
            on_toggle=_toggle_read,
            read_state=read_gate.is_set,
            on_toggle_move=capture.save_toggle_pos,
            rect_visible=capture.load_rect_visible(),
            on_rect_toggle=capture.save_rect_visible,
            on_reset=reset_control.reset,
            ocr="english" if args.engine == "vision" else "burmese",
            style=style_control.current(),
            on_style=lambda s: style_control.set(s, announce=False),
            style_state=style_control.current,
            colour=colour_control.current(),
            on_colour=lambda c: colour_control.set(c, announce=False),
            colour_state=colour_control.current,
            pick_request=colour_control.pick_request,
        )
        worker = threading.Thread(target=run_loop,
                                  args=(args, watcher.current, stop_event, read_gate, reset_control, style_control,
                                        colour_control),
                                  daemon=True)
        worker.start()

        def _stop(*_args):
            stop_event.set()
            watcher.stop()

        signal.signal(signal.SIGINT, _stop)
        signal.signal(signal.SIGTERM, _stop)

        def _parent_watchdog():
            """Stop the frame/AppKit loop if the panel that spawned us disappears (SIGKILL etc.)."""
            while not stop_event.wait(1.0):
                if backends.parent_gone():
                    stop_event.set()
                    watcher.stop()
                    return

        threading.Thread(target=_parent_watchdog, name="parent-watchdog", daemon=True).start()

        region = watcher.current()
        print(f"watcher frame: x={region[0]} y={region[1]} w={region[2]} h={region[3]}")
        print(
            "drag inside the rectangle to move it, drag a handle to resize, "
            "click မြန်မာ/English on the floating pill to switch the OCR engine, "
            "click Line/Phrase on it to switch the subtitle style, "
            "click the left part of COLOUR on it to cycle Auto/White/Yellow, GET to pick the "
            "subtitle colour from the screen with the eyedropper, "
            "click READ on it to read/pause, RECT on it to show/hide the rectangle, "
            "Latest Subtitle on it to clear old/misread text and start fresh "
            "(drag it to move), Esc or Ctrl+C to stop\n",
            flush=True,
        )
        watcher.run()
        stop_event.set()
        # let run_loop finish so it closes the translator child (no orphan engine after quit)
        worker.join(timeout=3.0)
        return 0

    with capture.new_session() as sct:
        if args.select:
            print("Drag a rectangle, move/resize it with the handles, then press Enter (Esc to cancel)...")
            if 1 <= args.display < len(sct.monitors):
                select_display = args.display
            else:
                select_display, _ = monitor_under_mouse(sct)
            region = capture.select_region(sct, select_display)
            if region is None:
                print("selection cancelled", file=sys.stderr)
                return 1
            capture.save_region(region)
        elif args.region is not None:
            region = args.region
            capture.save_region(region)
        else:
            region = capture.load_region()
            if region is None:
                print(
                    "No region saved yet. Use --frame (draggable watcher), --select, or --region X,Y,W,H.",
                    file=sys.stderr,
                )
                return 2

    run_loop(args, lambda: region, stop_event, read_gate, reset_control, style_control, colour_control)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
