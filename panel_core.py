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

import paths

ROOT = paths.code_root()
WATCH = ROOT / "watch.py"

DEFAULTS = {"speed": 1.4, "fps": 3, "idle": True, "ocr": "burmese", "translate": True, "style": "line",
            "subtitle_color": "auto"}
STYLES = ("line", "stream")  # subtitle styles: completion policies of the text tank
COLOURS = ("auto", "white", "yellow")  # subtitle colour presets (Burmese OCR glyph mask)
_HEX_COLOUR = re.compile(r"^#(?:[0-9a-f]{3}|[0-9a-f]{6})$")


def is_colour(value) -> bool:
    """True when value is a valid subtitle colour: auto | white | yellow | #rgb | #rrggbb."""
    v = str(value or "").strip().lower()
    return v in COLOURS or bool(_HEX_COLOUR.match(v))


def normalize_colour(value) -> str:
    """Subtitle colour setting: "auto" | "white" | "yellow" | "#rrggbb" (anything else -> "auto").

    "auto" accepts white AND yellow/gold subtitle glyphs (the two common subtitle colours);
    "white" / "yellow" restrict the mask to one class; "#rrggbb" is a colour picked from the
    screen with the eyedropper (the OCR matches glyphs of a similar hue).
    """
    v = str(value or "").strip().lower()
    if v in COLOURS:
        return v
    if _HEX_COLOUR.match(v):
        if len(v) == 4:  # #rgb -> #rrggbb
            v = "#" + "".join(ch * 2 for ch in v[1:])
        return v
    return "auto"

# START press: the watcher shows the frame at once but starts PAUSED (--start-paused); OCR only
# begins when the user switches the READ toggle on (stdin "read on" -> watcher), so there is no
# fixed countdown. Settings changes / crash restarts keep the current READ state (start_paused=False
# when it was reading, True when it was paused).
READ_PAUSED_STATUS = "PAUSED — READ is off"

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
    if data.get("style") not in STYLES:
        data["style"] = "line"  # unknown / stale subtitle style (incl. the old "auto") -> Line
    data["subtitle_color"] = normalize_colour(data.get("subtitle_color"))
    return data


def save_settings(settings: dict, settings_path: Path | str) -> bool:
    try:
        target = Path(settings_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True
    except Exception:
        return False


def build_args(settings: dict, python: str | None = None, watch: Path | str | None = None,
               start_paused: bool | None = None) -> list[str]:
    """Build the watch.py argv for the given radio.json settings.

    start_paused: True (default) = a START press launches the watcher paused (--start-paused):
    the frame appears at once, OCR waits until the READ toggle is switched on. False = read
    immediately (restart on a settings change / after a crash keeps the READ state).
    """
    s = settings
    interval = 1.0 / float(s["fps"])
    english = str(s.get("ocr", "burmese")) == "english"
    style = str(s.get("style", "line"))
    if style not in STYLES:
        style = "line"
    args = [
        python or sys.executable, "-u", str(watch or WATCH),
        "--engine", "vision" if english else "burmese", "--speak", "--frame",
        "--interval", f"{interval:.3f}",
        "--speed", f"{float(s['speed']):.2f}",
        "--style", style,
        "--subtitle-color", normalize_colour(s.get("subtitle_color")),
    ]
    if english:
        args += ["--lang", "en-US"]  # Apple Vision, accurate level (default)
        # READ AS is fixed to Burmese: English OCR text always goes through VoxNexus-MT -> shoon voice
        args += ["--translate"]
    if s["idle"]:
        args += ["--idle-after", "10", "--idle-interval", "2"]
    else:
        args += ["--idle-interval", "0"]
    if start_paused is None:
        start_paused = True
    if start_paused:
        args += ["--start-paused"]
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
        self.reading = False  # READ toggle state reported by the watcher ([gate] lines)
        self.ocr: str | None = None  # OCR engine reported by the watcher ([ocr] lines)
        self.style: str | None = None  # subtitle style reported by the watcher ([style] lines)
        self.colour: str | None = None  # subtitle colour reported by the watcher ([color] lines)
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
        self.reading = False
        self.ocr = None
        self.style = None
        self.colour = None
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
        self.reading = False
        self.ocr = None
        self.style = None
        self.colour = None
        self.set_status("OFF AIR", "muted")

    def feed(self, line: str) -> set[str]:
        """Consume one watcher stdout line; return the names of the fields that changed.

        Fields: "status", "heard", "translated", "speak", "hint", "tank", "ocr", "style", "colour".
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
            # legacy countdown (--start-delay): "  [delay] 9 s until reading starts" ... "reading now"
            m = re.search(r"\[delay\]\s*(\d+)\s*s until", s)
            if m:
                self.set_status(f"WAITING {m.group(1)} s — switch to your video", "warn")
                changed.add("status")
            elif "reading now" in s:
                self.set_status("ON AIR — listening", "ok")
                changed.add("status")
        elif "[gate]" in s:
            # READ toggle: "  [gate] reading paused" / "  [gate] reading on"
            if "paused" in s:
                self.reading = False
                self.set_status(READ_PAUSED_STATUS, "warn")
            elif "reading on" in s:
                self.reading = True
                self.set_status("ON AIR — listening", "ok")
            changed.add("status")
        elif "[reset]" in s:
            # "Latest Subtitle": the watcher dropped old / misread text — clear the transcript too
            self.heard = "—"
            self.translated = "—"
            self.speak = "—"
            self._heard_parts = []
            self._heard_open = False
            self.tank_state = {"pending": "", "stable": 0, "queue": [], "spoken": [], "dropped": 0}
            if self.reading:
                self.set_status("ON AIR — listening", "ok")
            changed |= {"heard", "translated", "speak", "tank", "status"}
        elif s.startswith("[tank]"):
            try:
                self.tank_state = json.loads(s[len("[tank]"):].strip())
                changed.add("tank")
            except Exception:
                pass
        elif s.startswith("[ocr]"):
            # OCR row on the floating container: "  [ocr] engine burmese" / "... english"
            m = re.search(r"\[ocr\]\s*engine\s+(\w+)", s)
            if m and m.group(1) in ("burmese", "english"):
                self.ocr = m.group(1)
                changed.add("ocr")
        elif s.startswith("[style]"):
            # STYLE row / stdin "style X": "  [style] subtitle style line"
            m = re.search(r"\[style\]\s*subtitle style\s+(\w+)", s)
            if m and m.group(1) in STYLES:
                self.style = m.group(1)
                changed.add("style")
        elif s.startswith("[color]"):
            # GET COLOUR row (eyedropper) / stdin "color X": "  [color] subtitle colour #ffe000"
            m = re.search(r"\[color\]\s*subtitle colou?r\s+(\S+)", s)
            if m:
                colour = normalize_colour(m.group(1))
                if colour != self.colour:
                    self.colour = colour
                    changed.add("colour")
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
