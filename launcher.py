#!/usr/bin/env python3
"""RMSV desktop launcher — Dock app with an in-app window showing the web control panel.

    python launcher.py                 open RMSV (window with the web panel inside)
    python launcher.py --browser       open the panel in the default browser instead
    python launcher.py --autostart     start the watcher right away (default: wait for START)
    python launcher.py --no-open       serve only (headless; used by tests)

What it does:
  1. starts the local web panel server (web_gui.WebPanel + make_server, 127.0.0.1, port 8765+)
  2. macOS: NSApplication (Dock icon) + NSWindow + WKWebView loading the panel page
     (if WebKit is unavailable or --browser is given: the default browser is opened instead)
  3. one instance only (lock file in the data folder; a second launch focuses the browser tab)
  4. closing the window / Cmd+Q / the panel's "Quit app" button (POST /api/quit) stops the
     watcher and the server cleanly

The panel itself is the same HTML/CSS/JS as in the browser (web/index.html): one UI for the
app, the browser and — later — the Windows build (see docs/PLATFORMS.md).
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import paths
import web_gui

try:  # POSIX
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

try:  # Windows
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None  # type: ignore[assignment]

WINDOW_TITLE = "RMSV"
WINDOW_SIZE = (1180, 840)
WINDOW_MIN = (920, 640)
LOCK_NAME = "instance.lock"
URL_NAME = "instance.url"
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


# ---- links in the app window ------------------------------------------------
def is_local_url(url: str, hosts=LOCAL_HOSTS) -> bool:
    """True for http(s) URLs on the local panel server (stay inside the app window)."""
    try:
        parts = urlsplit(str(url))
    except ValueError:
        return False
    if parts.scheme not in ("http", "https"):
        return False
    return (parts.hostname or "").lower() in hosts


def external_url(url: str, hosts=LOCAL_HOSTS) -> str | None:
    """Return the URL when a link should open in the default browser, else None.

    Local panel URLs (http://127.0.0.1:<port>/...) and in-page schemes stay in
    the app window; everything else (support page, GitHub, mailto:...) goes to
    the system browser.
    """
    if not url:
        return None
    text = str(url).strip()
    if not text or any(ch.isspace() for ch in text):
        return None
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    if parts.scheme in ("http", "https"):
        return None if is_local_url(text, hosts) else text
    if parts.scheme == "mailto":
        return text
    return None


def open_external(url: str, opener=None) -> bool:
    """Open url in the default browser / mail client. Returns True on success."""
    if opener is None:
        def opener(target: str) -> bool:
            if sys.platform == "darwin":
                from AppKit import NSWorkspace
                from Foundation import NSURL
                return bool(NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(target)))
            return webbrowser.open(target)
    try:
        return bool(opener(url))
    except Exception as exc:
        print(f"[app] could not open {url}: {exc}", flush=True)
        return False


# ---- single instance --------------------------------------------------------
def _lock_file(handle) -> bool:
    """Try to take an exclusive, non-blocking lock on an open file handle."""
    try:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        if msvcrt is not None:  # pragma: no cover - Windows
            handle.seek(0)
            handle.write("x")
            handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return True
    except OSError:
        return False
    return True  # no locking available: do not block startup


def acquire_lock(data_dir: Path | str):
    """Hold the single-instance lock; returns the open file handle or None if already held."""
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    handle = open(data_dir / LOCK_NAME, "a+", encoding="utf-8")
    if not _lock_file(handle):
        handle.close()
        return None
    try:
        handle.seek(0)
        handle.truncate()
        handle.write(str(os.getpid()))
        handle.flush()
    except OSError:
        pass
    return handle


def write_instance_url(data_dir: Path | str, url: str) -> None:
    try:
        (Path(data_dir) / URL_NAME).write_text(url + "\n", encoding="utf-8")
    except OSError:
        pass


def read_instance_url(data_dir: Path | str) -> str | None:
    try:
        url = (Path(data_dir) / URL_NAME).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return url or None


def clear_instance_url(data_dir: Path | str, url: str | None = None) -> None:
    target = Path(data_dir) / URL_NAME
    try:
        if url is None or target.read_text(encoding="utf-8").strip() == url:
            target.unlink()
    except OSError:
        pass


# ---- server + panel ---------------------------------------------------------
class Launcher:
    """Owns the local web panel server; the GUI / browser front-end drives it."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8765, autostart: bool = False,
                 settings_path: Path | str | None = None, log_path: Path | str | None = None):
        self.host = host
        self.port = int(port)
        self.autostart = bool(autostart)
        self.panel = web_gui.WebPanel(
            settings_path=settings_path or paths.settings_path(),
            log_path=log_path or paths.frame_log_path(),
            autostart=autostart,
        )
        self.server: web_gui.WebServer | None = None
        self.url = ""
        self._thread: threading.Thread | None = None
        self._shut = threading.Lock()

    def start(self) -> str:
        """Bind the first free port in [port, port+20) and serve in a background thread."""
        last_error: Exception | None = None
        for port in range(self.port, self.port + 20):
            try:
                self.server = web_gui.make_server(self.panel, self.host, port)
                break
            except OSError as exc:
                last_error = exc
        if self.server is None:
            self.panel.shutdown()
            raise RuntimeError(f"cannot bind {self.host}:{self.port}..{self.port + 19}: {last_error}")
        port = self.server.server_address[1]
        if self.host in ("127.0.0.1", "0.0.0.0", "localhost"):
            self.url = f"http://127.0.0.1:{port}/"
        else:
            self.url = f"http://{self.host}:{port}/"
        self._thread = threading.Thread(
            target=self.server.serve_forever, kwargs={"poll_interval": 0.25},
            name="rmsv-web-panel", daemon=True,
        )
        self._thread.start()
        return self.url

    def shutdown(self) -> None:
        """Stop the watcher and the web server (idempotent; safe from any thread)."""
        with self._shut:
            self.panel.shutdown()
            server, self.server = self.server, None
            thread, self._thread = self._thread, None
        if server is not None:
            try:
                server.shutdown()
            except Exception:
                pass
            try:
                server.server_close()
            except Exception:
                pass
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def request_quit(self) -> None:
        """Called by POST /api/quit (the panel's "Quit app" button)."""
        cb = self.panel.quit_callback
        if callable(cb):
            cb()


# ---- browser mode -----------------------------------------------------------
def run_browser(launcher: Launcher, open_browser: bool = True) -> int:
    """Serve the panel and open the default browser; runs until SIGTERM/SIGINT."""
    stop = threading.Event()

    def _stop(_signum=None, _frame=None):
        stop.set()

    try:
        signal.signal(signal.SIGTERM, _stop)
        signal.signal(signal.SIGINT, _stop)
    except ValueError:  # not in the main thread
        pass
    if open_browser:
        def _open():
            try:
                webbrowser.open(launcher.url)
            except Exception as exc:
                print(f"[app] could not open browser: {exc}", flush=True)

        threading.Timer(0.4, _open).start()
    print(f"[app] RMSV panel: {launcher.url}", flush=True)
    while not stop.wait(0.5):
        if launcher.server is None:
            break
    launcher.shutdown()
    return 0


# ---- macOS window (WKWebView) -----------------------------------------------
def make_link_delegate(nsobject_cls):
    """Build the WKUIDelegate / WKNavigationDelegate class used by the app window.

    Local panel URLs stay in the window; any other link (support page, GitHub,
    social profiles, mailto:) is handed to ``open_external`` (default browser).
    """

    class LinkDelegate(nsobject_cls):
        def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(
                self, _webview, _config, action, _features):
            # target="_blank" / window.open: open in the default browser, never a popup window
            try:
                target = external_url(action.request().URL().absoluteString())
                if target:
                    open_external(target)
            except Exception as exc:
                print(f"[app] link error: {exc}", flush=True)
            return None

        def webView_decidePolicyForNavigationAction_decisionHandler_(self, _webview, action, handler):
            try:
                target = external_url(action.request().URL().absoluteString())
                if target:
                    # never let the app window leave the local panel — open it in the browser
                    open_external(target)
                    handler(0)  # WKNavigationActionPolicyCancel
                    return
            except Exception as exc:
                print(f"[app] navigation error: {exc}", flush=True)
            handler(1)  # WKNavigationActionPolicyAllow

    return LinkDelegate


def run_gui(launcher: Launcher, icon_path: Path | None = None) -> int:
    """Dock app: NSApplication + NSWindow + WKWebView showing the local web panel."""
    try:
        from AppKit import (
            NSApplication,
            NSApplicationActivationPolicyRegular,
            NSBackingStoreBuffered,
            NSImage,
            NSMakeRect,
            NSMakeSize,
            NSMenu,
            NSMenuItem,
            NSViewHeightSizable,
            NSViewWidthSizable,
            NSWindow,
            NSWindowStyleMaskClosable,
            NSWindowStyleMaskMiniaturizable,
            NSWindowStyleMaskResizable,
            NSWindowStyleMaskTitled,
        )
        from Foundation import NSObject, NSURL, NSURLRequest
        from PyObjCTools import AppHelper
        from WebKit import WKWebView, WKWebViewConfiguration
    except Exception as exc:
        print(f"[app] WebKit window unavailable ({exc}); using the browser instead", flush=True)
        return run_browser(launcher, open_browser=True)

    state: dict = {}

    class AppDelegate(NSObject):
        def applicationDidFinishLaunching_(self, _note):
            pass

        def applicationShouldTerminateAfterLastWindowClosed_(self, _sender):
            return True

        def applicationWillTerminate_(self, _note):
            launcher.shutdown()

    class MenuController(NSObject):
        def reloadPage_(self, _sender):
            webview = state.get("webview")
            if webview is not None:
                webview.reload()

        def goHome_(self, _sender):
            webview = state.get("webview")
            if webview is not None:
                webview.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(launcher.url)))

    def _menu_item(title: str, action: str, key: str = "", target=None):
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, action, key)
        if target is not None:
            item.setTarget_(target)
        return item

    def build_menu(app, controller) -> None:
        main_menu = NSMenu.alloc().init()

        app_menu = NSMenu.alloc().initWithTitle_(WINDOW_TITLE)
        app_menu.addItem_(_menu_item(f"About {WINDOW_TITLE}", "orderFrontStandardAboutPanel:", ""))
        app_menu.addItem_(NSMenuItem.separatorItem())
        app_menu.addItem_(_menu_item(f"Hide {WINDOW_TITLE}", "hide:", "h"))
        app_menu.addItem_(_menu_item("Hide Others", "hideOtherApplications:", "h"))
        app_menu.addItem_(NSMenuItem.separatorItem())
        app_menu.addItem_(_menu_item(f"Quit {WINDOW_TITLE}", "terminate:", "q"))
        app_item = NSMenuItem.alloc().init()
        app_item.setSubmenu_(app_menu)
        main_menu.addItem_(app_item)

        edit_menu = NSMenu.alloc().initWithTitle_("Edit")
        for title, action, key in (
            ("Undo", "undo:", "z"), ("Redo", "redo:", "Z"),
            ("Cut", "cut:", "x"), ("Copy", "copy:", "c"), ("Paste", "paste:", "v"),
            ("Select All", "selectAll:", "a"),
        ):
            edit_menu.addItem_(_menu_item(title, action, key))
        edit_item = NSMenuItem.alloc().init()
        edit_item.setSubmenu_(edit_menu)
        main_menu.addItem_(edit_item)

        view_menu = NSMenu.alloc().initWithTitle_("View")
        view_menu.addItem_(_menu_item("Reload", "reloadPage:", "r", controller))
        view_menu.addItem_(_menu_item("Home", "goHome:", "h", controller))
        view_item = NSMenuItem.alloc().init()
        view_item.setSubmenu_(view_menu)
        main_menu.addItem_(view_item)

        win_menu = NSMenu.alloc().initWithTitle_("Window")
        win_menu.addItem_(_menu_item("Minimize", "performMiniaturize:", "m"))
        win_menu.addItem_(_menu_item("Zoom", "performZoom:", ""))
        win_menu.addItem_(_menu_item("Close", "performClose:", "w"))
        win_item = NSMenuItem.alloc().init()
        win_item.setSubmenu_(win_menu)
        main_menu.addItem_(win_item)

        app.setMainMenu_(main_menu)
        app.setWindowsMenu_(win_menu)

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
    delegate = AppDelegate.alloc().init()
    app.setDelegate_(delegate)

    width, height = WINDOW_SIZE
    style = (NSWindowStyleMaskTitled | NSWindowStyleMaskClosable
             | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable)
    window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
        NSMakeRect(0, 0, width, height), style, NSBackingStoreBuffered, False)
    window.setTitle_(WINDOW_TITLE)
    window.setMinSize_(NSMakeSize(*WINDOW_MIN))
    window.setReleasedWhenClosed_(False)
    window.center()

    config = WKWebViewConfiguration.alloc().init()
    webview = WKWebView.alloc().initWithFrame_configuration_(NSMakeRect(0, 0, width, height), config)
    webview.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
    webview.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(launcher.url)))
    window.setContentView_(webview)

    if icon_path is not None and Path(icon_path).is_file():
        try:
            icon = NSImage.alloc().initWithContentsOfFile_(str(icon_path))
            if icon is not None:
                app.setApplicationIconImage_(icon)
        except Exception:
            pass

    controller = MenuController.alloc().init()
    build_menu(app, controller)
    state["webview"] = webview
    state["window"] = window

    link_delegate = make_link_delegate(NSObject).alloc().init()
    state["link_delegate"] = link_delegate  # WKWebView keeps delegates weakly
    webview.setUIDelegate_(link_delegate)
    webview.setNavigationDelegate_(link_delegate)

    def _quit_from_panel():
        AppHelper.callAfter(app.terminate_, None)

    launcher.panel.quit_callback = _quit_from_panel

    def _sig(_signum, _frame):
        AppHelper.callAfter(app.terminate_, None)

    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)

    window.makeKeyAndOrderFront_(None)
    app.activateIgnoringOtherApps_(True)
    print(f"[app] RMSV window open: {launcher.url}", flush=True)
    try:
        AppHelper.runEventLoop()
    finally:
        launcher.shutdown()
    return 0


def default_icon() -> Path | None:
    """assets/icon_1024.png when it exists (used as the Dock icon outside the bundle)."""
    icon = paths.code_root() / "assets" / "icon_1024.png"
    return icon if icon.is_file() else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RMSV desktop app launcher")
    parser.add_argument("--browser", action="store_true",
                        help="open the panel in the default browser instead of the app window")
    parser.add_argument("--autostart", action="store_true", help="start the watcher right away")
    parser.add_argument("--port", type=int, default=8765, help="first port to try (default 8765)")
    parser.add_argument("--no-open", action="store_true", help="serve only, no window or browser")
    parser.add_argument("--no-lock", action="store_true", help="skip the single-instance lock")
    args = parser.parse_args(argv)

    data_dir = paths.ensure_data_dir()
    lock = None
    if not args.no_lock:
        lock = acquire_lock(data_dir)
        if lock is None:
            url = read_instance_url(data_dir) or f"http://127.0.0.1:{args.port}/"
            print(f"[app] RMSV is already running: {url}", flush=True)
            if not args.no_open and not args.browser:
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
            return 0

    launcher = Launcher(port=args.port, autostart=args.autostart)
    try:
        url = launcher.start()
    except Exception as exc:
        print(f"[app] {exc}", flush=True)
        launcher.shutdown()
        if lock is not None:
            lock.close()
        return 1
    write_instance_url(data_dir, url)
    print(f"[app] RMSV {paths.APP_VERSION} panel: {url}  |  settings: {launcher.panel.settings_path}", flush=True)

    try:
        if args.no_open:
            return run_browser(launcher, open_browser=False)
        if args.browser or sys.platform != "darwin":
            return run_browser(launcher, open_browser=True)
        return run_gui(launcher, icon_path=default_icon())
    finally:
        launcher.shutdown()
        clear_instance_url(data_dir, url)
        if lock is not None:
            try:
                lock.close()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
