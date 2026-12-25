"""Floating watcher frame on Windows — NOT IMPLEMENTED YET (see docs/PLATFORMS.md).

Planned: a Tkinter overlay (Tk() with overrideredirect(True), attributes("-topmost", True),
attributes("-transparentcolor", ...)) that draws the same rectangle and the same 6-row
container (COLOUR/GET, style, OCR engine switch, READ, RECT, Latest Subtitle) and calls the same callbacks:

    WatcherFrame(monitor, main_height, initial=None, on_change=None, toggle_pos=None,
                 on_toggle=None, read_state=None, on_toggle_move=None, rect_visible=None,
                 on_rect_toggle=None, on_reset=None, ocr=None, on_ocr=None)
    .current() -> (x, y, w, h)   .stop()   .run()
"""

from __future__ import annotations

from . import BackendUnavailable

PLATFORM = "windows"

_MESSAGE = (
    "the floating watcher frame is only implemented for macOS so far — "
    "Windows overlay is planned (see docs/PLATFORMS.md)"
)


def prepare() -> None:
    raise BackendUnavailable(_MESSAGE)


def frame_class():
    raise BackendUnavailable(_MESSAGE)


def mouse_location() -> tuple[float, float] | None:
    """Not available yet — watch.py falls back to the main display when this is None."""
    return None
