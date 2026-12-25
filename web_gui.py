#!/usr/bin/env python3
"""Subtitle Radio - web control panel (browser instead of the tkinter window).

    .venv/bin/python -u web_gui.py               open the web panel (watcher stopped)
    .venv/bin/python -u web_gui.py --autostart   open the web panel and start listening
    .venv/bin/python -u web_gui.py --host 0.0.0.0   also reachable from a phone on the same Wi-Fi
    .venv/bin/python -u web_gui.py --no-open --port 8765   headless (no browser launch)

Same controls and the same watcher process as radio_gui.py (they share panel_core.py and
radio.json): START/STOP, speech speed, OCR rate, OCR engine (Burmese | English), subtitle
style (Line | Phrase), subtitle colour (Auto | White | Yellow | Get colour eyedropper),
idle slow-down, NOW READING (spoken text, HEARD BY OCR, TRANSLATED -> BURMESE), the TEXT TANK
view and a live log of the watcher output. English OCR text is always translated to
Burmese for the voice (READ AS is fixed to Burmese and not shown in the UI).

The page is plain HTML/CSS/JS served from web/index.html; state is polled from /api/state
every 0.5 s and every button is a small JSON POST. No third-party packages, stdlib only.
"""

from __future__ import annotations

import argparse
import json
import signal
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import backends
import panel_core
import paths

ROOT = paths.code_root()
WATCH = ROOT / "watch.py"
SETTINGS = paths.settings_path()
REGION = paths.region_path()
INDEX = paths.web_dir() / "index.html"
LOG_PATH = paths.frame_log_path()  # copy of the watcher output for debugging

SPEEDS = (1.2, 1.3, 1.4, 1.5, 1.6)
FPS_CHOICES = (1, 2, 3, 4)
LOG_KEEP = 300


_perm_cache: tuple[float, dict] | None = None


def permission_info(max_age: float = 0.5) -> dict:
    """Screen Recording status for the onboarding banner (platform backend).

    Cached for `max_age` seconds because /api/state is polled twice a second.
    """
    global _perm_cache
    now = time.monotonic()
    if _perm_cache is not None and now - _perm_cache[0] < max_age:
        return dict(_perm_cache[1])
    try:
        perm = backends.permissions()
        info = {
            "required": bool(perm.permission_required()),
            "screen": perm.screen_recording_status(),
            "platform": backends.platform_name(),
        }
    except Exception:
        info = {"required": False, "screen": None, "platform": backends.platform_name()}
    _perm_cache = (now, info)
    return dict(info)


def region_text() -> str:
    """Current watcher frame rectangle as 'x=.. y=.. w=.. h=..' (or '' when unknown)."""
    try:
        data = json.loads(REGION.read_text(encoding="utf-8"))
        x, y, w, h = (int(v) for v in data["region"])
        return f"x={x} y={y} w={w} h={h}"
    except Exception:
        return ""


def lan_ip() -> str | None:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("10.255.255.255", 1))  # UDP connect: no packet is sent
            return sock.getsockname()[0]
        finally:
            sock.close()
    except Exception:
        return None


class WebPanel:
    """Headless equivalent of radio_gui.RadioApp: owns the watcher child and its state."""

    def __init__(self, settings_path: Path | str = SETTINGS, log_path: Path | str = LOG_PATH,
                 autostart: bool = False):
        self._lock = threading.RLock()  # guards the state / settings / proc fields
        self._life = threading.RLock()  # serialises start / stop / restart (never held by pollers)
        self.settings_path = Path(settings_path)
        self.log_path = Path(log_path)
        self.settings = panel_core.load_settings(self.settings_path)
        self.state = panel_core.PanelState()
        self.proc: subprocess.Popen | None = None
        self.reader: threading.Thread | None = None
        self._log_file = None
        self._user_stop = False
        self._started_at = 0.0
        self._crashes = 0  # consecutive quick watcher exits (auto-restart guard)
        self._closing = False
        self._read_on = False  # READ toggle state of the running watcher (False = paused)
        self._log: deque[str] = deque(maxlen=LOG_KEEP)
        self._log_rev = 0
        self._restart_timer: threading.Timer | None = None
        # desktop app launcher: called by POST /api/quit ("Quit app" button); None in browser mode
        self.quit_callback = None
        if autostart:
            self.start()

    # ---- process management -----------------------------------------------
    def build_args(self, start_paused: bool | None = None) -> list[str]:
        return panel_core.build_args(self.settings, start_paused=start_paused)

    def start(self) -> None:
        with self._life:
            self._start_locked(start_paused=True)  # START press -> frame on screen, reading paused

    def _start_locked(self, start_paused: bool = True) -> None:
        with self._lock:
            if self.proc is not None or self._closing:
                return
            self._user_stop = False
            self._started_at = time.monotonic()
            self._read_on = not start_paused
            self.state.reset_for_start()
            self._log.clear()
            self._log_rev += 1
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                self._log_file = open(self.log_path, "w", encoding="utf-8")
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
                self.state.set_status(f"FAILED TO START — {exc}", "danger")
                self._close_log()
                return
            proc = self.proc
            self.reader = threading.Thread(target=self._read_loop, args=(proc,), daemon=True)
            self.reader.start()

    def stop(self, wait: bool = True) -> None:
        with self._life:
            self._stop_locked(wait=wait)

    def _stop_locked(self, wait: bool = True) -> None:
        with self._lock:
            self._user_stop = True
            if self._restart_timer is not None:
                self._restart_timer.cancel()
                self._restart_timer = None
            proc = self.proc
            reader = self.reader
            self.proc = None
            self.reader = None
            if proc is not None:
                self.state.set_status("STOPPING…", "warn")  # consistent while the child exits
        if proc is not None:
            try:
                proc.terminate()
                if wait:
                    try:
                        proc.wait(timeout=4)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        try:
                            proc.wait(timeout=2)
                        except Exception:
                            pass
            except Exception:
                pass
            if reader is not None and reader is not threading.current_thread():
                reader.join(timeout=2)  # let _read_loop see EOF before the pipe is closed
            try:
                if proc.stdout is not None:
                    proc.stdout.close()
            except Exception:
                pass
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
        with self._lock:
            self._close_log()
            self.state.reset_for_stop()
            self._read_on = False

    def toggle(self) -> None:
        with self._life:
            with self._lock:
                running = self.proc is not None
            if running:
                self._stop_locked()
            else:
                self._start_locked(start_paused=True)

    def set_read(self, on: bool) -> None:
        """Switch OCR reading on/off in the running watcher (the READ toggle / POST /api/read)."""
        on = bool(on)
        with self._life:
            with self._lock:
                proc = self.proc
                if proc is None or proc.stdin is None:
                    raise RuntimeError("watcher is not running")
                try:
                    proc.stdin.write("read on\n" if on else "read off\n")
                    proc.stdin.flush()
                except Exception as exc:
                    raise RuntimeError(f"cannot control the watcher: {exc}") from exc
                self._read_on = on
                if on:
                    self.state.set_status("ON AIR — listening", "ok")
                else:
                    self.state.set_status(panel_core.READ_PAUSED_STATUS, "warn")

    def reset_old_text(self) -> None:
        """"Latest Subtitle": tell the running watcher to drop old / misread text and start fresh."""
        with self._life:
            with self._lock:
                proc = self.proc
                if proc is None or proc.stdin is None:
                    raise RuntimeError("watcher is not running")
                try:
                    proc.stdin.write("reset\n")
                    proc.stdin.flush()
                except Exception as exc:
                    raise RuntimeError(f"cannot control the watcher: {exc}") from exc

    def set_style(self, style: str) -> None:
        """Switch the subtitle style of the running watcher live (no restart, READ unchanged).

        Sends "style line|stream" over stdin; the watcher calls TextTank.set_style() and
        echoes "[style] subtitle style ...". Raises ValueError for an unknown style and
        RuntimeError when the watcher is not running (the saved setting still applies on start).
        """
        style = str(style or "").strip().lower()
        if style not in panel_core.STYLES:
            raise ValueError("style must be 'line' or 'stream'")
        with self._life:
            with self._lock:
                proc = self.proc
                if proc is None or proc.stdin is None:
                    raise RuntimeError("watcher is not running")
                try:
                    proc.stdin.write(f"style {style}\n")
                    proc.stdin.flush()
                except Exception as exc:
                    raise RuntimeError(f"cannot control the watcher: {exc}") from exc
                self.state.style = style

    def set_colour(self, colour: str) -> None:
        """Switch the subtitle colour of the running watcher live (no restart, READ unchanged).

        Sends "color auto|white|yellow|#rrggbb" over stdin; the watcher switches its Burmese OCR
        glyph mask and echoes "[color] subtitle colour ...". Raises ValueError for an invalid
        value and RuntimeError when the watcher is not running (the saved setting applies on start).
        """
        if not panel_core.is_colour(colour):
            raise ValueError("subtitle_color must be auto, white, yellow or #rrggbb")
        colour = panel_core.normalize_colour(colour)
        with self._life:
            with self._lock:
                proc = self.proc
                if proc is None or proc.stdin is None:
                    raise RuntimeError("watcher is not running")
                try:
                    proc.stdin.write(f"color {colour}\n")
                    proc.stdin.flush()
                except Exception as exc:
                    raise RuntimeError(f"cannot control the watcher: {exc}") from exc
                self.state.colour = colour

    def pick_colour(self) -> None:
        """Ask the running watcher to open the screen eyedropper (NSColorSampler loupe).

        Sends "pick" over stdin; the pill shows the loupe and the clicked colour comes back as
        a "[color] subtitle colour #rrggbb" line (saved to radio.json like a preset change).
        """
        with self._life:
            with self._lock:
                proc = self.proc
                if proc is None or proc.stdin is None:
                    raise RuntimeError("watcher is not running")
                try:
                    proc.stdin.write("pick\n")
                    proc.stdin.flush()
                except Exception as exc:
                    raise RuntimeError(f"cannot control the watcher: {exc}") from exc

    def _close_log(self) -> None:
        if self._log_file is not None:
            try:
                self._log_file.close()
            except Exception:
                pass
            self._log_file = None

    def _restart_if_running(self) -> None:
        """Settings changed: stop the watcher and start it again with the new arguments.

        Settings changed: stop the watcher and start it again with the new arguments, keeping
        the READ state (reading on stays on, paused stays paused).
        """
        with self._life:
            with self._lock:
                running = self.proc is not None
                was_reading = self._read_on
            if not running:
                return
            self._stop_locked(wait=True)
            if self._closing:
                return
            self._start_locked(start_paused=not was_reading)

    def _restart_after_crash(self) -> None:
        with self._life:
            with self._lock:
                self._restart_timer = None
                do_start = self.proc is None and not self._user_stop and not self._closing
                was_reading = self._read_on
            if do_start:
                self._start_locked(start_paused=not was_reading)

    def _read_loop(self, proc: subprocess.Popen) -> None:
        try:
            for raw in proc.stdout:
                line = raw.rstrip("\n")
                log_file = self._log_file
                if log_file is not None:
                    try:
                        log_file.write(line + "\n")
                        log_file.flush()
                    except Exception:
                        pass
                with self._lock:
                    self._log.append(line)
                    self._log_rev += 1
                    changed = self.state.feed(line)
                    if line.strip().startswith("[gate]"):
                        self._read_on = self.state.reading
                    ocr_mode = self.state.ocr if "ocr" in changed else None
                    style_mode = None
                    if "style" in changed and self.state.style is not None:
                        if str(self.settings.get("style", "line")) != self.state.style:
                            style_mode = self.state.style
                    colour_mode = None
                    if "colour" in changed and self.state.colour is not None:
                        if panel_core.normalize_colour(self.settings.get("subtitle_color")) != self.state.colour:
                            colour_mode = self.state.colour
                if ocr_mode is not None:
                    # OCR row on the floating container: save + restart with the new engine
                    threading.Thread(target=self._apply_ocr_mode, args=(ocr_mode,), daemon=True).start()
                if style_mode is not None:
                    # STYLE row on the floating container: save + apply live (no restart)
                    threading.Thread(target=self._apply_style_mode, args=(style_mode,), daemon=True).start()
                if colour_mode is not None:
                    # COLOUR row / GET eyedropper on the floating container: save (already live)
                    threading.Thread(target=self._apply_colour_mode, args=(colour_mode,), daemon=True).start()
        except Exception:
            pass
        finally:
            try:
                if proc.stdout is not None:
                    proc.stdout.close()
            except Exception:
                pass
            self._on_proc_exit(proc)

    def _apply_ocr_mode(self, mode: str) -> None:
        """OCR row click on the floating container: persist the engine and restart the watcher.

        The running watcher already shows the new mode; update_settings() saves radio.json and
        restarts the watcher with the other engine (keeping the READ state) — if the setting
        already matches (startup "[ocr] engine ..." line) nothing is restarted.
        """
        try:
            self.update_settings({"ocr": mode})
        except Exception:
            pass

    def _apply_style_mode(self, style: str) -> None:
        """STYLE row click on the floating container: persist the style (already applied live).

        The running watcher already switched; update_settings() saves radio.json and sends the
        same "style X" once more (a no-op in the tank) — no restart, READ stays as it is.
        """
        try:
            self.update_settings({"style": style})
        except Exception:
            pass

    def _apply_colour_mode(self, colour: str) -> None:
        """COLOUR row / GET eyedropper on the floating container: persist the colour (already live).

        The running watcher already switched; update_settings() saves radio.json and sends the
        same "color X" once more (a no-op in ColourControl) — no restart, READ stays as it is.
        """
        try:
            self.update_settings({"subtitle_color": colour})
        except Exception:
            pass

    def _on_proc_exit(self, proc: subprocess.Popen) -> None:
        with self._lock:
            if self.proc is not proc:
                return  # stopped by the user: stop() already reset the UI state
            ran = time.monotonic() - self._started_at
            self.proc = None
            self._read_on = False
            try:
                if proc.stdin is not None:
                    proc.stdin.close()
            except Exception:
                pass
            self._close_log()
            if ran >= 20.0:
                self._crashes = 0  # it ran fine for a while: not a crash loop
            if not self._user_stop and self._crashes < 3 and not self._closing:
                self._crashes += 1
                self.state.set_status(f"WATCHER EXITED — restarting ({self._crashes}/3)…", "warn")
                timer = threading.Timer(1.2, self._restart_after_crash)
                timer.daemon = True
                self._restart_timer = timer
                timer.start()
            else:
                self.state.set_status("STOPPED", "muted")

    def shutdown(self) -> None:
        self._closing = True
        self.stop(wait=True)

    # ---- settings ---------------------------------------------------------
    def update_settings(self, patch: dict) -> None:
        """Validate + apply a settings patch (radio.json), restarting the watcher if needed.

        The subtitle style and the subtitle colour are applied LIVE over stdin ("style X" /
        "color X") — no restart, READ unchanged; every other setting still restarts the watcher
        (keeping the READ state).
        """
        if not isinstance(patch, dict):
            raise ValueError("settings must be a JSON object")
        style_live = None
        colour_live = None
        restart = False
        with self._lock:
            s = self.settings
            changed = False
            if "speed" in patch:
                try:
                    v = round(float(patch["speed"]), 2)
                except (TypeError, ValueError):
                    raise ValueError("speed must be a number")
                if not 0.5 <= v <= 3.0:
                    raise ValueError("speed must be between 0.5 and 3.0")
                if abs(v - float(s["speed"])) > 1e-9:
                    s["speed"] = v
                    changed = True
                    restart = True
            if "fps" in patch:
                try:
                    v = int(patch["fps"])
                except (TypeError, ValueError):
                    raise ValueError("fps must be an integer")
                if not 1 <= v <= 10:
                    raise ValueError("fps must be between 1 and 10")
                if int(s["fps"]) != v:
                    s["fps"] = v
                    changed = True
                    restart = True
            if "idle" in patch:
                v = bool(patch["idle"])
                if bool(s["idle"]) != v:
                    s["idle"] = v
                    changed = True
                    restart = True
            if "ocr" in patch:
                v = str(patch["ocr"])
                if v not in ("burmese", "english"):
                    raise ValueError("ocr must be 'burmese' or 'english'")
                if str(s.get("ocr", "burmese")) != v:
                    s["ocr"] = v
                    changed = True
                    restart = True
            if "style" in patch:
                v = str(patch["style"]).strip().lower()
                if v not in panel_core.STYLES:
                    raise ValueError("style must be 'line' or 'stream'")
                if str(s.get("style", "line")) != v:
                    s["style"] = v
                    changed = True
                    style_live = v
            if "subtitle_color" in patch:
                if not panel_core.is_colour(patch["subtitle_color"]):
                    raise ValueError("subtitle_color must be auto, white, yellow or #rrggbb")
                v = panel_core.normalize_colour(patch["subtitle_color"])
                if panel_core.normalize_colour(s.get("subtitle_color")) != v:
                    s["subtitle_color"] = v
                    changed = True
                    colour_live = v
            if "translate" in patch:
                # READ AS is fixed to Burmese and hidden from the UI: reject attempts to switch it off
                if not bool(patch["translate"]):
                    raise ValueError("read-as is fixed to Burmese")
            if changed:
                panel_core.save_settings(s, self.settings_path)
        if style_live is not None:
            try:
                self.set_style(style_live)  # live: stdin "style X", no restart
            except RuntimeError:
                pass  # not running: the saved style is passed as --style on the next start
        if colour_live is not None:
            try:
                self.set_colour(colour_live)  # live: stdin "color X", no restart
            except RuntimeError:
                pass  # not running: the saved colour is passed as --subtitle-color on the next start
        if restart:
            self._restart_if_running()

    # ---- state for the browser -------------------------------------------
    def snapshot(self) -> dict:
        with self._lock:
            st = self.state
            return {
                "running": self.proc is not None,
                "read": bool(self._read_on),
                "style": st.style or str(self.settings.get("style", "line")),
                "colour": st.colour or panel_core.normalize_colour(self.settings.get("subtitle_color")),
                "status": st.status_text,
                "tone": st.status_tone,
                "heard": st.heard,
                "translated": st.translated,
                "speak": st.speak,
                "hint": st.hint,
                "tank": st.tank_state,
                "settings": dict(self.settings),
                "log": list(self._log),
                "log_rev": self._log_rev,
                "region": region_text(),
                "uptime": round(time.monotonic() - self._started_at, 1) if self.proc is not None else 0.0,
                "server_time": time.time(),
                "version": paths.APP_VERSION,
                "developer": paths.DEVELOPER,
                "support": paths.SUPPORT_URL,
                "social": [{"name": n, "url": u} for n, u in paths.SOCIAL_LINKS],
                "desktop": callable(getattr(self, "quit_callback", None)),
                "bundled": paths.is_bundled(),
                "permission": permission_info(),
            }


class Handler(BaseHTTPRequestHandler):
    server_version = "SubtitleRadioWeb/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep stdout clean; errors are logged explicitly
        pass

    @property
    def panel(self) -> WebPanel:
        return self.server.panel  # type: ignore[attr-defined]

    # -- helpers ------------------------------------------------------------
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def _origin_ok(self) -> bool:
        """Reject cross-site POSTs (a random web page must not drive the watcher)."""
        origin = self.headers.get("Origin")
        if not origin:
            return True
        host = self.headers.get("Host", "")
        return origin in (f"http://{host}", f"https://{host}")

    # -- routes -------------------------------------------------------------
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            try:
                body = INDEX.read_bytes()
            except OSError:
                self._send(500, b"web/index.html is missing", "text/plain; charset=utf-8")
                return
            self._send(200, body, "text/html; charset=utf-8")
        elif path == "/api/state":
            self._json(self.panel.snapshot())
        elif path in ("/favicon.ico", "/icon.png"):
            icon = paths.code_root() / "assets" / "icon_256.png"
            try:
                body = icon.read_bytes()
            except OSError:
                self._send(204, b"", "image/png")
                return
            self._send(200, body, "image/png")
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        if not self._origin_ok():
            self._json({"error": "forbidden origin"}, 403)
            return
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(min(max(length, 0), 65536)) if length > 0 else b""
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            self._json({"error": "invalid JSON body"}, 400)
            return
        if path == "/api/start":
            self.panel.start()
            self._json(self.panel.snapshot())
        elif path == "/api/stop":
            self.panel.stop()
            self._json(self.panel.snapshot())
        elif path == "/api/toggle":
            self.panel.toggle()
            self._json(self.panel.snapshot())
        elif path == "/api/read":
            on = data.get("on")
            if not isinstance(on, bool):
                self._json({"error": "on must be true or false", **self.panel.snapshot()}, 400)
                return
            try:
                self.panel.set_read(on)
            except RuntimeError as exc:
                self._json({"error": str(exc), **self.panel.snapshot()}, 409)
                return
            self._json(self.panel.snapshot())
        elif path == "/api/reset":
            try:
                self.panel.reset_old_text()
            except RuntimeError as exc:
                self._json({"error": str(exc), **self.panel.snapshot()}, 409)
                return
            self._json(self.panel.snapshot())
        elif path == "/api/settings":
            try:
                self.panel.update_settings(data)
            except ValueError as exc:
                self._json({"error": str(exc), **self.panel.snapshot()}, 400)
                return
            self._json(self.panel.snapshot())
        elif path == "/api/color/pick":
            # Get colour: the watcher's floating pill opens the screen eyedropper loupe
            try:
                self.panel.pick_colour()
            except RuntimeError as exc:
                self._json({"error": str(exc), **self.panel.snapshot()}, 409)
                return
            self._json(self.panel.snapshot())
        elif path == "/api/permission":
            # onboarding: check / ask macOS for Screen Recording / open System Settings
            action = str(data.get("action", "check"))
            try:
                perm = backends.permissions()
                if action == "allow":
                    perm.request_screen_recording()
                    perm.open_screen_recording_settings()
                elif action == "open_settings":
                    perm.open_screen_recording_settings()
                elif action not in ("check", "recheck"):
                    self._json({"error": "action must be check, allow or open_settings",
                                "permission": permission_info(0.0)}, 400)
                    return
            except Exception as exc:
                self._json({"error": str(exc), "permission": permission_info(0.0)}, 500)
                return
            self._json({"ok": True, "action": action, "permission": permission_info(0.0)})
        elif path == "/api/quit":
            cb = getattr(self.panel, "quit_callback", None)
            if not callable(cb):
                self._json({"error": "quit is only available in the desktop app",
                            **self.panel.snapshot()}, 409)
                return
            self._json({"ok": True})
            threading.Timer(0.15, cb).start()
        else:
            self._json({"error": "not found"}, 404)


class WebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, panel: WebPanel):
        self.panel = panel
        super().__init__(addr, Handler)


def make_server(panel: WebPanel, host: str = "127.0.0.1", port: int = 8765) -> WebServer:
    return WebServer((host, port), panel)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Subtitle Radio web control panel")
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind address; 0.0.0.0 also lets a phone on the same Wi-Fi control it")
    parser.add_argument("--port", type=int, default=8765, help="port (default 8765)")
    parser.add_argument("--autostart", action="store_true", help="start the watcher right away")
    parser.add_argument("--no-open", action="store_true", help="do not open the browser")
    args = parser.parse_args(argv)

    panel = WebPanel(autostart=args.autostart)
    server = None
    last_error: Exception | None = None
    for port in range(args.port, args.port + 20):
        try:
            server = make_server(panel, args.host, port)
            break
        except OSError as exc:
            last_error = exc
    if server is None:
        print(f"[web] cannot bind {args.host}:{args.port}..{args.port + 19}: {last_error}", flush=True)
        panel.shutdown()
        return 1
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/" if args.host in ("0.0.0.0", "127.0.0.1", "localhost") else f"http://{args.host}:{port}/"
    print(f"[web] Subtitle Radio web panel: {url}", flush=True)
    if args.host == "0.0.0.0":
        ip = lan_ip()
        if ip:
            print(f"[web] phone / other device on the same Wi-Fi: http://{ip}:{port}/", flush=True)
    print(f"[web] settings: {panel.settings}  |  watcher log: {panel.log_path}", flush=True)

    def _shutdown(_signum=None, _frame=None):
        threading.Thread(target=_stop, daemon=True).start()

    def _stop():
        panel.stop(wait=True)
        try:
            server.shutdown()
        except Exception:
            pass

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    if not args.no_open:
        def _open():
            time.sleep(0.4)
            try:
                webbrowser.open(url)
            except Exception as exc:
                print(f"[web] could not open browser: {exc}", flush=True)

        threading.Thread(target=_open, daemon=True).start()

    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        panel.shutdown()
        try:
            server.server_close()
        except Exception:
            pass
        print("[web] stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
