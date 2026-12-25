#!/usr/bin/env python3
"""Subtitle Radio - small control panel to start/stop the subtitle watcher.

    .venv/bin/python radio_gui.py               open the panel (watcher stopped)
    .venv/bin/python radio_gui.py --autostart   open the panel and start listening

The panel launches `watch.py --frame --speak ...` as a child process, shows what
is being read/spoken, the full text-tank state (lines ready to read in order,
the held line, what is playing/next, recent spoken lines) and lets you change
speech speed, OCR rate and the idle slow-down without touching the terminal.
Settings are kept in radio.json.
The watcher frame itself can be dragged to any monitor; its position is saved
in region.json and restored next time.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path


def _fix_tk_env() -> None:
    """Point Tcl/Tk at the libraries bundled with this Python (needed for venv builds)."""
    if os.environ.get("TCL_LIBRARY") and os.environ.get("TK_LIBRARY"):
        return
    lib = Path(sys.base_prefix) / "lib"
    for tcl_name, tk_name in (("tcl9.0", "tk9.0"), ("tcl8.6", "tk8.6")):
        init = lib / tcl_name / "init.tcl"
        if init.exists():
            os.environ.setdefault("TCL_LIBRARY", str(init.parent))
            tk_dir = lib / tk_name
            if (tk_dir / "tk.tcl").exists():
                os.environ.setdefault("TK_LIBRARY", str(tk_dir))
            return


_fix_tk_env()

import tkinter as tk  # noqa: E402

import panel_core  # noqa: E402
import paths  # noqa: E402

ROOT = paths.code_root()
WATCH = panel_core.WATCH
SETTINGS = paths.settings_path()
LOG_PATH = paths.frame_log_path()  # copy of the watcher output for debugging

BG = "#11151b"
PANEL = "#1a212b"
PANEL2 = "#26303d"
ACCENT = "#00e08a"
ACCENT_DIM = "#0d3a2b"
TEXT = "#e8eef5"
MUTED = "#8794a5"
DANGER = "#ff5d6c"
WARN = "#ffb454"
FONT = "Helvetica Neue"

DEFAULTS = panel_core.DEFAULTS


def load_settings() -> dict:
    return panel_core.load_settings(SETTINGS)


class FlatButton(tk.Label):
    """tk.Label styled as a flat button (native tk.Button ignores bg colours on macOS)."""

    def __init__(self, parent, text, command, bg=PANEL2, fg=TEXT, font=(FONT, 9, "bold"),
                 padx=12, pady=5, **kw):
        super().__init__(parent, text=text, bg=bg, fg=fg, font=font, padx=padx, pady=pady,
                         cursor="pointinghand", **kw)
        self._command = command
        self.bind("<Button-1>", lambda _e: self._command())

    def set_style(self, bg: str, fg: str) -> None:
        self.config(bg=bg, fg=fg)


class RadioApp:
    def __init__(self, root: tk.Tk, autostart: bool = False):
        self.root = root
        self.settings = load_settings()
        self.state = panel_core.PanelState()  # watcher-output parser shared with web_gui.py
        self.proc: subprocess.Popen | None = None
        self.reader: threading.Thread | None = None
        self.log_q: queue.Queue = queue.Queue()
        self._log_file = None
        self.tank_state: dict = {}  # latest [tank] snapshot from the watcher
        self._user_stop = False  # True while the user asked to stop (vs. watcher exited by itself)
        self._started_at = 0.0  # monotonic time the current watcher was launched
        self._crashes = 0  # consecutive quick watcher exits (auto-restart guard)
        self._closing = False  # shutdown() already ran
        self._panel_mapped = False  # the Tk window has been visible on a Space at least once
        self._read_on = False  # READ toggle state of the running watcher (False = paused)

        root.title("Subtitle Radio")
        root.configure(bg=BG)
        # The panel is resizable (drag any edge/corner): the TEXT TANK card expands with the
        # window and the size is chosen in _fit_to_screen() after the UI is built. A resizable
        # window also avoids the Tk 9 bug that discards a non-resizable geometry taller than
        # the usable screen area (window collapsing to 200x200 or crashing Tk).
        root.resizable(True, True)
        # NOTE: no root.attributes("-topmost", True) here: Tk's -topmost combined with a busy
        # CPU at launch (the watcher child loading OCR models) could leave the window ordered
        # on no Space (invisible). The always-on-top level is set on the NSWindow directly in
        # _bring_to_front / _keep_front (NSScreenSaverWindowLevel), which is higher anyway.
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build_ui()
        self._fit_to_screen()
        root.after(100, self._poll)
        # bring the panel to the front (the process is started from a background shell,
        # so macOS would otherwise leave the window behind the current app / on another Space)
        root.after(300, self._bring_to_front)
        root.after(1200, self._bring_to_front)
        root.after(1000, self._keep_front)
        if autostart:
            # wait until the panel window is really on screen before spawning the watcher:
            # the child's heavy OCR import at launch could starve Tk and leave the panel invisible
            root.after(150, lambda: self._autostart_when_ready(0))

    def _panel_window(self):
        from AppKit import NSApplication

        for win in NSApplication.sharedApplication().windows():
            if str(win.title()) == "Subtitle Radio":
                return win
        return None

    def _keep_front(self) -> None:
        """Re-assert the panel above fullscreen apps / other Spaces (like the watcher frame)."""
        if self._closing:
            return
        try:
            from AppKit import (
                NSScreenSaverWindowLevel,
                NSWindowCollectionBehaviorCanJoinAllSpaces,
                NSWindowCollectionBehaviorFullScreenAuxiliary,
                NSWindowCollectionBehaviorIgnoresCycle,
                NSWindowCollectionBehaviorStationary,
            )

            win = self._panel_window()
            # a minimized panel must stay in the Dock: ordering it front would immediately
            # un-minimize it, which made the yellow minimize button look broken.
            if win is not None and not win.isMiniaturized():
                if win.isOnActiveSpace() or (int(win.occlusionState()) & 2):  # 2 = NSWindowOcclusionStateVisible
                    self._panel_mapped = True
                elif not self._panel_mapped and win.isVisible() and win.frame().size.width >= 300:
                    # Tk has finished mapping the window with our real geometry, it just lives
                    # on another Space (e.g. the panel was started while a fullscreen app was
                    # in front): safe to style it now, and CanJoinAllSpaces + orderFrontRegardless
                    # pulls it onto the current Space.
                    self._panel_mapped = True
                # Never style the NSWindow before Tk has finished mapping it (not visible on any
                # Space yet): re-ordering / changing collection behavior mid-map is what left the
                # panel invisible on no Space when the machine was busy. Once it has been mapped,
                # re-assert every second like the watcher frame does — switching to/from another
                # app's fullscreen Space can otherwise leave the panel hidden behind it.
                if self._panel_mapped:
                    win.setLevel_(NSScreenSaverWindowLevel)
                    win.setCollectionBehavior_(
                        NSWindowCollectionBehaviorCanJoinAllSpaces
                        | NSWindowCollectionBehaviorStationary
                        | NSWindowCollectionBehaviorFullScreenAuxiliary
                        | NSWindowCollectionBehaviorIgnoresCycle
                    )
                    win.setHidesOnDeactivate_(False)
                    win.setCanHide_(False)
                    win.orderFrontRegardless()
        except Exception as exc:
            print(f"[gui] keep-front failed: {exc}", flush=True)
        self.root.after(1000, self._keep_front)

    def _bring_to_front(self) -> None:
        """Let Tk map the window and ask macOS to activate the app (no NSWindow poking here)."""
        if self._closing:
            return
        try:
            self.root.deiconify()
            self.root.lift()
            from AppKit import NSApplication

            NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        except Exception as exc:
            print(f"[gui] bring-to-front failed: {exc}", flush=True)

    def _panel_onscreen(self) -> bool:
        """True when the panel NSWindow is mapped on the active Space and visible."""
        try:
            from AppKit import NSWindowOcclusionStateVisible

            win = self._panel_window()
            if win is None or win.isMiniaturized():
                return False
            return bool(win.isOnActiveSpace() and (win.occlusionState() & NSWindowOcclusionStateVisible))
        except Exception:
            return True  # cannot tell: don't block autostart

    def _autostart_when_ready(self, attempt: int) -> None:
        """Start the watcher once the panel is on screen (retry ~5 s, then start anyway)."""
        if self.proc is not None:
            return
        if self._panel_onscreen() or attempt >= 33:
            self.start()
            return
        self.root.after(150, lambda: self._autostart_when_ready(attempt + 1))

    # ---- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        pad = {"padx": 18}

        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", pady=(10, 2), **pad)
        tk.Label(header, text="SUBTITLE RADIO", bg=BG, fg=TEXT, font=(FONT, 17, "bold")).pack(side="left")
        self.dot = tk.Canvas(header, width=14, height=14, bg=BG, highlightthickness=0)
        self.dot_id = self.dot.create_oval(2, 2, 12, 12, fill="#3a4654", outline="")
        self.dot.pack(side="right")

        self.status_var = tk.StringVar(value="OFF AIR")
        self.status_lbl = tk.Label(self.root, textvariable=self.status_var, bg=BG, fg=MUTED,
                                   font=(FONT, 11, "bold"), anchor="w")
        self.status_lbl.pack(fill="x", **pad)

        # now speaking card
        card = tk.Frame(self.root, bg=PANEL, highlightbackground=PANEL2, highlightthickness=1)
        card.pack(fill="x", pady=(10, 8), **pad)
        tk.Label(card, text="NOW READING", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold"), anchor="w").pack(
            fill="x", padx=12, pady=(8, 2))
        self.speak_var = tk.StringVar(value="—")
        tk.Label(card, textvariable=self.speak_var, bg=PANEL, fg=TEXT, font=(FONT, 13),
                 wraplength=350, justify="left", anchor="w", height=2).pack(fill="x", padx=12, pady=(0, 4))
        tk.Label(card, text="HEARD BY OCR", bg=PANEL, fg=MUTED, font=(FONT, 8, "bold"), anchor="w").pack(
            fill="x", padx=12, pady=(2, 0))
        self.heard_var = tk.StringVar(value="—")
        tk.Label(card, textvariable=self.heard_var, bg=PANEL, fg=MUTED, font=(FONT, 10),
                 wraplength=350, justify="left", anchor="w").pack(fill="x", padx=12, pady=(0, 4))
        tk.Label(card, text="TRANSLATED → BURMESE", bg=PANEL, fg=MUTED, font=(FONT, 8, "bold"), anchor="w").pack(
            fill="x", padx=12, pady=(2, 0))
        self.translated_var = tk.StringVar(value="—")
        tk.Label(card, textvariable=self.translated_var, bg=PANEL, fg=ACCENT, font=(FONT, 10),
                 wraplength=350, justify="left", anchor="w").pack(fill="x", padx=12, pady=(0, 8))

        # text tank card: what is queued / held / being spoken (debugging view)
        tank_card = tk.Frame(self.root, bg=PANEL, highlightbackground=PANEL2, highlightthickness=1)
        tank_card.pack(fill="both", expand=True, pady=(0, 8), **pad)
        tank_head = tk.Frame(tank_card, bg=PANEL)
        tank_head.pack(fill="x", padx=12, pady=(8, 2))
        tk.Label(tank_head, text="TEXT TANK", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        self.tank_count_var = tk.StringVar(value="")
        tk.Label(tank_head, textvariable=self.tank_count_var, bg=PANEL, fg=ACCENT,
                 font=(FONT, 9, "bold")).pack(side="right")
        tank_body = tk.Frame(tank_card, bg=PANEL)
        tank_body.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.tank_text = tk.Text(
            tank_body, height=3, bg=PANEL, fg=TEXT, font=(FONT, 10), bd=0, highlightthickness=0,
            wrap="word", state="disabled", cursor="arrow", selectbackground=PANEL2,
            padx=0, pady=0, spacing1=0, spacing3=1,
        )
        self.tank_text.pack(fill="both", expand=True)
        # no native scrollbar (it renders bright on macOS); mouse wheel scrolls the list
        self.tank_text.bind("<MouseWheel>", self._on_tank_wheel)
        self.tank_text.bind("<Button-4>", lambda _e: self.tank_text.yview_scroll(-3, "units"))
        self.tank_text.bind("<Button-5>", lambda _e: self.tank_text.yview_scroll(3, "units"))
        self.tank_text.tag_configure("head", foreground=MUTED, font=(FONT, 8, "bold"))
        self.tank_text.tag_configure("next", foreground=ACCENT, font=(FONT, 10, "bold"))
        self.tank_text.tag_configure("norm", foreground=TEXT, font=(FONT, 10))
        self.tank_text.tag_configure("dim", foreground=MUTED, font=(FONT, 10))
        self.tank_text.tag_configure("hold", foreground=WARN, font=(FONT, 10))
        self._render_tank()

        # controls card
        controls = tk.Frame(self.root, bg=PANEL, highlightbackground=PANEL2, highlightthickness=1)
        controls.pack(fill="x", pady=(2, 10), **pad)

        # speed
        row = tk.Frame(controls, bg=PANEL)
        row.pack(fill="x", padx=12, pady=(10, 2))
        tk.Label(row, text="SPEECH SPEED", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        self.speed_var = tk.StringVar(value=f"{float(self.settings['speed']):.2f}×")
        tk.Label(row, textvariable=self.speed_var, bg=PANEL, fg=ACCENT, font=(FONT, 11, "bold")).pack(side="right")
        row_speed = tk.Frame(controls, bg=PANEL)
        row_speed.pack(fill="x", padx=12, pady=(2, 8))
        self.speed_buttons: dict[float, FlatButton] = {}
        for sp in (1.2, 1.3, 1.4, 1.5, 1.6):
            b = FlatButton(row_speed, f"{sp:.1f}×", lambda v=sp: self._set_speed(v), padx=10, pady=4)
            b.pack(side="left", padx=(0, 4))
            self.speed_buttons[sp] = b

        # fps + monitor
        row2 = tk.Frame(controls, bg=PANEL)
        row2.pack(fill="x", padx=12, pady=(4, 4))
        tk.Label(row2, text="OCR RATE", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        self.fps_buttons: dict[int, FlatButton] = {}
        for fps in (4, 3, 2, 1):
            b = FlatButton(row2, f"{fps} fps", lambda f=fps: self._set_fps(f), padx=10, pady=3)
            b.pack(side="right", padx=(4, 0))
            self.fps_buttons[fps] = b

        row3 = tk.Frame(controls, bg=PANEL)
        row3.pack(fill="x", padx=12, pady=(2, 4))
        tk.Label(row3, text="OCR ENGINE", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        self.ocr_buttons: dict[str, FlatButton] = {}
        # packed right-to-left: "Burmese" sits left of "English"
        for key, label in (("english", "English"), ("burmese", "Burmese")):
            b = FlatButton(row3, label, lambda k=key: self._set_ocr(k), padx=10, pady=3)
            b.pack(side="right", padx=(4, 0))
            self.ocr_buttons[key] = b

        row_style = tk.Frame(controls, bg=PANEL)
        row_style.pack(fill="x", padx=12, pady=(2, 4))
        tk.Label(row_style, text="SUBTITLE STYLE", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        self.style_buttons: dict[str, FlatButton] = {}
        # packed right-to-left: Auto | Line | Phrase (switches live, no restart)
        for key, label in (("line", "Line"), ("stream", "Phrase")):
            b = FlatButton(row_style, label, lambda k=key: self._set_style(k), padx=10, pady=3)
            b.pack(side="right", padx=(4, 0))
            self.style_buttons[key] = b

        row_colour = tk.Frame(controls, bg=PANEL)
        row_colour.pack(fill="x", padx=12, pady=(2, 4))
        tk.Label(row_colour, text="SUBTITLE COLOUR", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        self.colour_buttons: dict[str, FlatButton] = {}
        # packed right-to-left: Auto | White | Yellow | Pick… (live, no restart; Pick = eyedropper loupe)
        self.pick_btn = FlatButton(row_colour, "Pick…", lambda: self._pick_colour(), padx=10, pady=3)
        self.pick_btn.pack(side="right", padx=(4, 0))
        for key, label in (("yellow", "Yellow"), ("white", "White"), ("auto", "Auto")):
            b = FlatButton(row_colour, label, lambda k=key: self._set_colour(k), padx=10, pady=3)
            b.pack(side="right", padx=(4, 0))
            self.colour_buttons[key] = b

        # READ AS is fixed to Burmese (English OCR text is always translated for the voice) and is
        # deliberately not shown in the panel: see panel_core.load_settings().

        row_frame = tk.Frame(controls, bg=PANEL)
        row_frame.pack(fill="x", padx=12, pady=(2, 4))
        tk.Label(row_frame, text="FRAME", bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(side="left")
        tk.Label(row_frame, text="drag it to any monitor", bg=PANEL, fg=TEXT, font=(FONT, 10)).pack(side="right")

        # idle
        row4 = tk.Frame(controls, bg=PANEL)
        row4.pack(fill="x", padx=12, pady=(2, 4))
        self.idle_var = tk.BooleanVar(value=bool(self.settings["idle"]))
        tk.Checkbutton(
            row4, text="Slow OCR when no subtitle (10s → 2s)", variable=self.idle_var,
            bg=PANEL, fg=TEXT, selectcolor=PANEL2, activebackground=PANEL, activeforeground=TEXT,
            font=(FONT, 10), highlightthickness=0, bd=0, command=self._on_idle_toggle,
        ).pack(side="left")

        # READ toggle: START shows the frame with reading paused; switch this on when you are
        # back on your video (no fixed countdown). Off again = pause reading, watcher keeps running.
        row_read = tk.Frame(controls, bg=PANEL)
        row_read.pack(fill="x", padx=12, pady=(2, 10))
        self.read_var = tk.BooleanVar(value=False)
        self.read_chk = tk.Checkbutton(
            row_read, text="READ  —  switch on to read the rectangle", variable=self.read_var,
            bg=PANEL, fg=ACCENT, selectcolor=PANEL2, activebackground=PANEL, activeforeground=TEXT,
            font=(FONT, 10, "bold"), highlightthickness=0, bd=0, command=self._on_read_toggle,
            state="disabled",
        )
        self.read_chk.pack(side="left")
        # "Latest Subtitle": clear old / misread text from the tank and speaker, ready for the next one
        self.latest_btn = FlatButton(
            row_read, text="Latest Subtitle", command=self.reset_old_text,
            bg=PANEL2, fg=DANGER, font=(FONT, 9, "bold"), padx=8, pady=3,
        )
        self.latest_btn.pack(side="right")

        # start / stop
        self.start_btn = FlatButton(
            self.root, text="▶   START LISTENING", command=self.toggle,
            bg=ACCENT, fg="#04150e", font=(FONT, 15, "bold"), pady=12,
        )
        self.start_btn.pack(fill="x", padx=18, pady=(0, 8))

        self.hint_var = tk.StringVar(value="")
        tk.Label(self.root, textvariable=self.hint_var, bg=BG, fg=MUTED, font=(FONT, 9)).pack(pady=(0, 4))

        self._refresh_buttons()

    def _fit_to_screen(self) -> None:
        """Pick the initial panel size for the current display; the window stays resizable.

        The TEXT TANK card has `expand=True` and the Text widget starts at its 3-line
        minimum, so the tank area absorbs any extra height the user (or the initial size)
        gives the window. Default height is 826 px on the usual 1470x956 display (~10 tank
        lines) and is clamped to the usable screen height on smaller displays (e.g. 713 on
        1280x832 when the external monitor is off, ~4 tank lines). The minimum window size
        is the height where every control is visible with the 3-line tank.
        """
        try:
            self.root.update_idletasks()
            limit_w = int(self.root.wm_maxsize()[0]) or self.root.winfo_screenwidth()
            limit_h = int(self.root.wm_maxsize()[1]) or (self.root.winfo_screenheight() - 80)
            width = min(420, limit_w)
            min_h = min(self.root.winfo_reqheight(), limit_h)
            height = min(max(min_h, 826), limit_h)
            self.root.minsize(min(380, width), min_h)
            self.root.geometry(f"{width}x{height}")
        except Exception as exc:
            print(f"[gui] fit-to-screen failed: {exc}", flush=True)

    def _refresh_buttons(self) -> None:
        for fps, b in self.fps_buttons.items():
            on = int(self.settings["fps"]) == fps
            b.set_style(ACCENT if on else PANEL2, "#04150e" if on else TEXT)
        for sp, b in self.speed_buttons.items():
            on = abs(float(self.settings["speed"]) - sp) < 0.026
            b.set_style(ACCENT if on else PANEL2, "#04150e" if on else TEXT)
        ocr = str(self.settings.get("ocr", "burmese"))
        for key, b in self.ocr_buttons.items():
            on = key == ocr
            b.set_style(ACCENT if on else PANEL2, "#04150e" if on else TEXT)
        style = str(self.settings.get("style", "line"))
        for key, b in self.style_buttons.items():
            on = key == style
            b.set_style(ACCENT if on else PANEL2, "#04150e" if on else TEXT)
        colour = panel_core.normalize_colour(self.settings.get("subtitle_color"))
        for key, b in self.colour_buttons.items():
            on = key == colour
            b.set_style(ACCENT if on else PANEL2, "#04150e" if on else TEXT)
        try:
            self.pick_btn.config(text="Pick…" if colour in panel_core.COLOURS else f"Pick… {colour}")
        except Exception:
            pass

    def _set_status(self, text: str, color: str, dot: str) -> None:
        try:
            self.status_var.set(text)
            self.status_lbl.config(fg=color)
            self.dot.itemconfig(self.dot_id, fill=dot)
        except Exception:
            pass  # widgets already destroyed while shutting down

    # ---- setting handlers -------------------------------------------------
    def _set_speed(self, speed: float) -> None:
        if abs(speed - float(self.settings["speed"])) < 1e-6:
            return
        self.settings["speed"] = round(speed, 2)
        self.speed_var.set(f"{speed:.2f}×")
        self._save()
        self._refresh_buttons()
        self._restart_if_running()

    def _set_fps(self, fps: int) -> None:
        if int(self.settings["fps"]) == fps:
            return
        self.settings["fps"] = fps
        self._save()
        self._refresh_buttons()
        self._restart_if_running()

    def _on_idle_toggle(self) -> None:
        self.settings["idle"] = bool(self.idle_var.get())
        self._save()
        self._restart_if_running()

    def _on_read_toggle(self) -> None:
        self.set_read(bool(self.read_var.get()))

    def set_read(self, on: bool) -> None:
        """Switch OCR reading on/off in the running watcher (READ toggle)."""
        on = bool(on)
        proc = self.proc
        if proc is None or proc.stdin is None:
            self.read_var.set(False)
            return
        try:
            proc.stdin.write("read on\n" if on else "read off\n")
            proc.stdin.flush()
        except Exception as exc:
            print(f"[gui] cannot control the watcher: {exc}", flush=True)
            return
        self._read_on = on
        if on:
            self.state.set_status("ON AIR — listening", "ok")
        else:
            self.state.set_status(panel_core.READ_PAUSED_STATUS, "warn")
        self._set_status(self.state.status_text, *panel_core.TONES[self.state.status_tone])

    def reset_old_text(self) -> None:
        """"Latest Subtitle": tell the running watcher to drop old / misread text and start fresh."""
        proc = self.proc
        if proc is None or proc.stdin is None:
            return
        try:
            proc.stdin.write("reset\n")
            proc.stdin.flush()
        except Exception as exc:
            print(f"[gui] cannot control the watcher: {exc}", flush=True)

    def _set_ocr(self, value: str) -> None:
        """Switch the OCR engine: 'burmese' (BurVision) or 'english' (Apple Vision, en-US)."""
        if str(self.settings.get("ocr", "burmese")) == value:
            return
        self.settings["ocr"] = value
        self._save()
        self._refresh_buttons()
        self._restart_if_running()

    def _set_style(self, value: str) -> None:
        """Switch the subtitle style live (line | stream): no restart, READ unchanged."""
        if value not in panel_core.STYLES:
            return
        if str(self.settings.get("style", "line")) == value:
            return
        self.settings["style"] = value
        self._save()
        self._refresh_buttons()
        proc = self.proc
        if proc is not None and proc.stdin is not None:
            try:
                proc.stdin.write(f"style {value}\n")
                proc.stdin.flush()
            except Exception as exc:
                print(f"[gui] cannot control the watcher: {exc}", flush=True)

    def _set_colour(self, value: str) -> None:
        """Switch the subtitle colour live (auto | white | yellow | #rrggbb): no restart, READ unchanged."""
        if not panel_core.is_colour(value):
            return
        value = panel_core.normalize_colour(value)
        if panel_core.normalize_colour(self.settings.get("subtitle_color")) == value:
            return
        self.settings["subtitle_color"] = value
        self._save()
        self._refresh_buttons()
        proc = self.proc
        if proc is not None and proc.stdin is not None:
            try:
                proc.stdin.write(f"color {value}\n")
                proc.stdin.flush()
            except Exception as exc:
                print(f"[gui] cannot control the watcher: {exc}", flush=True)

    def _pick_colour(self) -> None:
        """Open the screen eyedropper (NSColorSampler loupe) in the watcher; the result comes back
        as a "[color] subtitle colour #rrggbb" line and is saved like a preset change."""
        proc = self.proc
        if proc is None or proc.stdin is None:
            return
        try:
            proc.stdin.write("pick\n")
            proc.stdin.flush()
        except Exception as exc:
            print(f"[gui] cannot control the watcher: {exc}", flush=True)

    def _save(self) -> None:
        panel_core.save_settings(self.settings, SETTINGS)

    # ---- process management -----------------------------------------------
    def build_args(self, start_paused: bool | None = None) -> list[str]:
        return panel_core.build_args(self.settings, start_paused=start_paused)

    def start(self, start_paused: bool = True) -> None:
        if self.proc is not None:
            return
        self._user_stop = False
        self._started_at = time.monotonic()
        self._read_on = not start_paused
        self.state.reset_for_start()
        self.speak_var.set(self.state.speak)
        self.heard_var.set(self.state.heard)
        self.translated_var.set(self.state.translated)
        self.tank_state = self.state.tank_state
        self._render_tank()
        self.hint_var.set(self.state.hint)
        self._set_status(self.state.status_text, *panel_core.TONES[self.state.status_tone])
        try:
            LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
            self._log_file = open(LOG_PATH, "w", encoding="utf-8")
        except Exception:
            self._log_file = None
        try:
            self.proc = subprocess.Popen(
                self.build_args(start_paused=start_paused), cwd=str(ROOT),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, encoding="utf-8", errors="replace",
            )
        except Exception as exc:
            self.proc = None
            self._read_on = False
            self._set_status(f"FAILED TO START — {exc}", DANGER, DANGER)
            return
        self.reader = threading.Thread(target=self._read_loop, args=(self.proc,), daemon=True)
        self.reader.start()
        try:
            self.read_var.set(self._read_on)
            self.read_chk.config(state="normal")
        except Exception:
            pass
        self.start_btn.config(text="■   STOP")
        self.start_btn.set_style(DANGER, "#1a0508")

    def stop(self, wait: bool = True) -> None:
        self._user_stop = True
        proc = self.proc
        self.proc = None
        if proc is not None:
            try:
                proc.terminate()
                if wait:
                    try:
                        proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        proc.kill()
            except Exception:
                pass
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
        self._read_on = False
        try:
            self.read_var.set(False)
            self.read_chk.config(state="disabled")
        except Exception:
            pass
        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None
        self.state.reset_for_stop()
        self.tank_state = self.state.tank_state
        self._render_tank()
        try:
            self.speak_var.set(self.state.speak)
            self.heard_var.set(self.state.heard)
            self.translated_var.set(self.state.translated)
            self.hint_var.set(self.state.hint)
        except Exception:
            pass
        self.start_btn.config(text="▶   START LISTENING")
        self.start_btn.set_style(ACCENT, "#04150e")
        self._set_status(self.state.status_text, *panel_core.TONES[self.state.status_tone])

    def _restart_if_running(self) -> None:
        if self.proc is None:
            return
        was_reading = self._read_on
        self.stop(wait=True)
        # a settings change keeps the READ state (no START countdown / pause reset)
        self.root.after(350, lambda: self.start(start_paused=not was_reading))

    def toggle(self) -> None:
        if self.proc is None:
            self.start()
        else:
            self.stop()

    def _read_loop(self, proc: subprocess.Popen) -> None:
        try:
            for line in proc.stdout:
                line = line.rstrip("\n")
                if self._log_file is not None:
                    try:
                        self._log_file.write(line + "\n")
                        self._log_file.flush()
                    except Exception:
                        pass
                self.log_q.put(line)
        except Exception:
            pass
        self.log_q.put(("__exit__", proc))

    def _restart_after_crash(self) -> None:
        """Auto-restart the watcher after an unexpected exit (unless the user stopped it)."""
        if self.proc is None and not self._user_stop:
            self.start(start_paused=not self._read_on)

    # ---- log parsing ------------------------------------------------------
    def _poll(self) -> None:
        if self._closing:
            return
        try:
            while True:
                line = self.log_q.get_nowait()
                if isinstance(line, tuple) and line[0] == "__exit__":
                    proc = line[1]
                    if self.proc is not None and self.proc is proc:
                        ran = time.monotonic() - self._started_at
                        self.proc = None
                        self._read_on = False
                        try:
                            self.read_var.set(False)
                            self.read_chk.config(state="disabled")
                        except Exception:
                            pass
                        self.start_btn.config(text="▶   START LISTENING")
                        self.start_btn.set_style(ACCENT, "#04150e")
                        if ran >= 20.0:
                            self._crashes = 0  # it ran fine for a while: not a crash loop
                        if not self._user_stop and self._crashes < 3:
                            self._crashes += 1
                            self._set_status(f"WATCHER EXITED — restarting ({self._crashes}/3)…", WARN, WARN)
                            self.root.after(1200, self._restart_after_crash)
                        else:
                            self._set_status("STOPPED", MUTED, "#3a4654")
                    continue
                self._handle_line(line)
        except queue.Empty:
            pass
        except Exception:
            if self._closing:
                return
            raise
        if not self._closing:
            try:
                self.root.after(100, self._poll)
            except Exception:
                pass

    def _handle_line(self, line: str) -> None:
        """Parse one watcher stdout line with the shared PanelState and mirror it to the widgets."""
        changed = self.state.feed(line)
        if line.strip().startswith("[gate]"):
            self._read_on = self.state.reading
            try:
                self.read_var.set(self._read_on)
            except Exception:
                pass
        if not changed:
            return
        if "status" in changed:
            self._set_status(self.state.status_text, *panel_core.TONES[self.state.status_tone])
        if "hint" in changed:
            self.hint_var.set(self.state.hint)
        if "speak" in changed:
            self.speak_var.set(self.state.speak)
        if "heard" in changed:
            self.heard_var.set(self.state.heard)
        if "translated" in changed:
            self.translated_var.set(self.state.translated)
        if "tank" in changed:
            self.tank_state = self.state.tank_state
            self._render_tank()
        if "ocr" in changed and self.state.ocr in ("burmese", "english"):
            # OCR row click on the floating container: save + restart with the new engine
            self._set_ocr(self.state.ocr)
        if "style" in changed and self.state.style in panel_core.STYLES:
            # STYLE row click on the floating container: save (already applied live)
            self._set_style(self.state.style)
        if "colour" in changed and self.state.colour is not None:
            # COLOUR row / GET (eyedropper) on the floating container: save (already applied live)
            self._set_colour(self.state.colour)

    def _on_tank_wheel(self, event):
        """Scroll the tank list with the mouse wheel (works while the Text is disabled)."""
        delta = getattr(event, "delta", 0)
        step = -1 if delta > 0 else 1
        if abs(delta) >= 3:
            step = -int(delta / 3)
        self.tank_text.yview_scroll(step, "units")
        return "break"

    def _render_tank(self) -> None:
        """Draw the tank contents: ready queue (in speaking order), held line, speaking/next."""
        st = self.tank_state or {}
        queue = list(st.get("queue") or [])
        pending = str(st.get("pending") or "")
        spoken = list(st.get("spoken") or [])
        synth = str(st.get("synth") or "")
        play = str(st.get("play") or "")
        rows: list[tuple[str, str]] = []

        def one(text: str) -> str:
            return text.replace("\n", " / ")

        self.tank_count_var.set(f"ready {len(queue)}  ·  hold {1 if pending else 0}")
        rows.append(("head", f"READY TO READ ({len(queue)})  — spoken in this order"))
        if queue:
            for i, item in enumerate(queue[:4]):
                rows.append(("next" if i == 0 else "norm", f" {i + 1}. {one(item)}"))
            if len(queue) > 4:
                rows.append(("dim", f"    … +{len(queue) - 4} more"))
        else:
            rows.append(("dim", "  — none waiting —"))
        rows.append(("head", "HOLDING  — not ready yet (still typing / unconfirmed)"))
        if pending:
            stable = int(st.get("stable") or 0)
            rows.append(("hold", f" · {one(pending)}   [{stable} frame{'s' if stable != 1 else ''}]"))
        else:
            rows.append(("dim", "  —"))
        rows.append(("head", "PLAYING / NEXT UP"))
        if play:
            rows.append(("next", f" ▶ {one(play)}"))
        if synth and synth != play:
            rows.append(("next", f" ⇢ {one(synth)}"))
        if not play and not synth:
            rows.append(("dim", "  —"))
        rows.append(("head", "SPOKEN  — last lines handed to TTS"))
        if spoken:
            for item in spoken[-2:]:
                rows.append(("dim", f" ✓ {one(item)}"))
        else:
            rows.append(("dim", "  —"))

        self.tank_text.config(state="normal")
        self.tank_text.delete("1.0", "end")
        for tag, text in rows:
            self.tank_text.insert("end", text + "\n", tag)
        self.tank_text.config(state="disabled")
        self.tank_text.see("1.0")

    def shutdown(self) -> None:
        """Stop the watcher and close the panel (window close button, SIGTERM, SIGINT)."""
        if self._closing:
            return
        self._closing = True
        try:
            self.stop(wait=True)
        except Exception:
            pass
        try:
            self.root.quit()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def on_close(self) -> None:
        self.shutdown()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Subtitle Radio control panel")
    parser.add_argument("--autostart", action="store_true", help="start the watcher right away")
    args = parser.parse_args(argv)

    root = tk.Tk()
    app = RadioApp(root, autostart=args.autostart)

    def _on_signal(_signum, _frame):
        # killed from a terminal / script: take the watcher child down too (no orphan frames)
        app.shutdown()

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
