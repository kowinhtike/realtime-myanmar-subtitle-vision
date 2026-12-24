"""Screen Recording permission on macOS (Quartz) + opening the right System Settings pane."""

from __future__ import annotations

import subprocess

PLATFORM = "macos"

#: System Settings → Privacy & Security → Screen Recording
SETTINGS_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"


def permission_required() -> bool:
    """macOS requires Screen Recording permission before a process may capture the screen."""
    return True


def screen_recording_status(preflight=None) -> bool | None:
    """True = allowed, False = not allowed, None = cannot tell (no Quartz / exception)."""
    if preflight is None:
        try:
            from Quartz import CGPreflightScreenCaptureAccess
        except Exception:
            return None
        preflight = CGPreflightScreenCaptureAccess
    try:
        result = preflight()
    except Exception:
        return None
    return None if result is None else bool(result)


def request_screen_recording(request=None) -> bool:
    """Ask macOS to show the Screen Recording prompt (the user still has to allow it in Settings)."""
    if request is None:
        try:
            from Quartz import CGRequestScreenCaptureAccess
        except Exception:
            return False
        request = CGRequestScreenCaptureAccess
    try:
        return bool(request())
    except Exception:
        return False


def open_screen_recording_settings(open_fn=None) -> bool:
    """Open System Settings directly on the Screen Recording page."""
    open_fn = subprocess.run if open_fn is None else open_fn
    try:
        open_fn(["open", SETTINGS_URL], check=False)
        return True
    except Exception:
        return False
