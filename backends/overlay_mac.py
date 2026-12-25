"""Floating watcher frame on macOS (AppKit) — thin adapter around watcher_frame.py."""

from __future__ import annotations

PLATFORM = "macos"


def prepare() -> None:
    """Link AppKit before the capture loop starts (the frame needs a GUI app)."""
    from AppKit import NSApplication  # noqa: F401


def frame_class():
    """WatcherFrame: the draggable/resizable rectangle + the 6-row floating container."""
    import watcher_frame

    return watcher_frame.WatcherFrame


def mouse_location() -> tuple[float, float] | None:
    """Mouse position in Cocoa screen coordinates (origin bottom-left of the main display)."""
    from AppKit import NSEvent

    loc = NSEvent.mouseLocation()
    return float(loc.x), float(loc.y)
