"""Shared control-panel logic used by both the tkinter panel (radio_gui.py) and the
web panel (web_gui.py).

Keeping this in one place means the two front-ends can never drift apart: they build
the same `watch.py` command line from the same `radio.json` settings and parse the
watcher stdout protocol with the same state machine.

    DEFAULTS / load_settings() / save_settings()  - radio.json
    build_args(settings)                          - watcher argv
    PanelState.feed(line)                         - watcher stdout line -> UI state
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WATCH = ROOT / "watch.py"

DEFAULTS = {"speed": 1.4, "fps": 3, "idle": True, "ocr": "burmese", "translate": True}

# Seconds between pressing START and the first OCR read. The watcher shows the frame at once
# but only starts reading after this grace period, so the user has time to switch back to the
# video they want subtitles from. Settings changes / crash restarts do NOT wait again.
START_DELAY = 10.0

# status tones -> (text colour, dot colour) used by the Tk panel; the web panel maps
# the same tones to its CSS variables.
TONES = {
    "ok": ("#00e08a", "#00e08a"),
    "warn": ("#ffb454", "#ffb454"),
    "danger": ("#ff5d6c", "#ff5d6c"),
    "muted": ("#8794a5", "#3a4654"),
}


def load_settings(settings_path: Path | str) -> dict:
    data = dict(DEFAULTS)
    try:
        saved = json.loads(Path(settings_path).read_text(encoding="utf-8"))
        for key in DEFAULTS:
            if key in saved:
                data[key] = saved[key]
    except Exception:
        pass
    # READ AS is fixed to Burmese (its control was removed from both panels): English OCR text is
    # always translated to Burmese right before TTS. A stale "translate": false in radio.json is ignored.
    data["translate"] = True
    return data


def save_settings(settings: dict, settings_path: Path | str) -> bool:
    try:
        Path(settings_path).write_text(
            json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True
    except Exception:
        return False


def build_args(settings: dict, python: str | None = None, watch: Path | str | None = None,
               start_delay: float | None = None) -> list[str]:
    """Build the watch.py argv for the given radio.json settings.

    start_delay: seconds before the first OCR read. None (default) = panel_core.START_DELAY
    (the grace period after a START press); 0 = read immediately (restart on a settings change
    or after a crash must not make the user wait again).
    """
    s = settings
    interval = 1.0 / float(s["fps"])
    tail_frames = max(10, int(round(6.0 / interval)))  # hold a punctuation-less line ~6 s
    english = str(s.get("ocr", "burmese")) == "english"
    args = [
        python or sys.executable, "-u", str(watch or WATCH),
        "--engine", "vision" if english else "burmese", "--speak", "--frame",
        "--interval", f"{interval:.3f}",
        "--speed", f"{float(s['speed']):.2f}",
        "--tail-frames", str(tail_frames),
    ]
    if english:
        args += ["--lang", "en-US"]  # Apple Vision, accurate level (default)
        # READ AS is fixed to Burmese: English OCR text always goes through VoxNexus-MT -> shoon voice
        args += ["--translate"]
    if s["idle"]:
        args += ["--idle-after", "10", "--idle-interval", "2"]
    else:
        args += ["--idle-interval", "0"]
    if start_delay is None:
        start_delay = START_DELAY
    if start_delay > 0:
        args += ["--start-delay", f"{float(start_delay):g}"]
    return args


class PanelState:
    """State machine fed with watcher stdout lines (the protocol in PROJECT_STATUS.md §6)."""

    def __init__(self) -> None:
        self.status_text = "OFF AIR"
        self.status_tone = "muted"
        self.heard = "—"
        self.translated = "—"
        self.speak = "—"
        self.hint = ""
        self.tank_state: dict = {}
        self._heard_parts: list[str] = []
        self._heard_open = False

    def set_status(self, text: str, tone: str = "muted") -> None:
        self.status_text = text
        self.status_tone = tone

    def reset_for_start(self) -> None:
        """Panel pressed START: clear the transcript and show STARTING."""
        self.speak = "—"
        self.heard = "—"
        self.translated = "—"
        self.hint = ""
        self._heard_parts = []
        self._heard_open = False
        self.tank_state = {}
        self.set_status("STARTING…", "warn")

    def reset_for_stop(self) -> None:
        """Panel pressed STOP (or watcher ended for good): clear the transcript, tank and translation."""
        self.speak = "—"
        self.heard = "—"
        self.translated = "—"
        self.hint = ""
        self._heard_parts = []
        self._heard_open = False
        self.tank_state = {}
        self.set_status("OFF AIR", "muted")

    def feed(self, line: str) -> set[str]:
        """Consume one watcher stdout line; return the names of the fields that changed.

        Fields: "status", "heard", "translated", "speak", "hint", "tank".
        """
        changed: set[str] = set()
        s = (line or "").strip()
        if not s:
            self._heard_open = False
            return changed
        # continuation of a multi-line OCR block: the watcher prints "[HH:MM:SS] line1\nline2  | scores ..."
        if self._heard_open and not s.startswith(("[", "-> tank", ".. synth", ">> speak", "watching:", "frame moved")):
            body = re.sub(r"\s+\|\s*scores.*$", "", s).strip()
            if body and body != "(no text)":
                self._heard_parts.append(body)
                self.heard = " / ".join(self._heard_parts)[:160]
                changed.add("heard")
            self._heard_open = "| scores" not in s
            return changed
        if s.startswith("watching:"):
            self.set_status("ON AIR — listening", "ok")
            self.hint = s.split("|")[0].replace("watching:", "").strip()
            changed |= {"status", "hint"}
        elif "-> tank:" in s:
            text = s.split("-> tank:", 1)[1].rsplit("(queue", 1)[0].strip()
            self.speak = text
            self.set_status("ON AIR — queued", "ok")
            changed |= {"speak", "status"}
        elif ">> speak:" in s:
            self.speak = s.split(">> speak:", 1)[1].strip()
            self.set_status("ON AIR — speaking", "ok")
            changed |= {"speak", "status"}
        elif s.startswith("[my]"):
            self.translated = s[4:].strip()[:160]
            changed.add("translated")
        elif "[idle]" in s:
            self.set_status("ON AIR — idle (OCR 2s)", "warn")
            changed.add("status")
        elif "[active]" in s:
            self.set_status("ON AIR — listening", "ok")
            changed.add("status")
        elif "[delay]" in s:
            # start grace period: "  [delay] 9 s until reading starts" ... "  [delay] reading now"
            m = re.search(r"\[delay\]\s*(\d+)\s*s until", s)
            if m:
                self.set_status(f"WAITING {m.group(1)} s — switch to your video", "warn")
                changed.add("status")
            elif "reading now" in s:
                self.set_status("ON AIR — listening", "ok")
                changed.add("status")
        elif s.startswith("[tank]"):
            try:
                self.tank_state = json.loads(s[len("[tank]"):].strip())
                changed.add("tank")
            except Exception:
                pass
        elif s.startswith("["):
            m = re.match(r"\[(\d\d:\d\d:\d\d)\] (.*)", s)
            if m:
                raw = m.group(2)
                body = re.sub(r"\s+\|\s*scores.*$", "", raw).strip()
                if body and body != "(no text)":
                    self._heard_parts = [body]
                    self.heard = " / ".join(self._heard_parts)[:160]
                    changed.add("heard")
                    # more lines of this OCR block may follow (the Vision engine prints no
                    # "| scores" suffix, so the block end is the next blank line / next block)
                    self._heard_open = True
                else:
                    self._heard_open = False
        elif "Traceback" in s or "Error" in s or "error:" in s:
            self.set_status("ERROR — check terminal", "danger")
            self.hint = s[:60]
            changed |= {"status", "hint"}
        return changed
