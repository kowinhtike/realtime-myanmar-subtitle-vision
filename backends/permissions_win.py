"""Screen capture permission on Windows: none is needed, so every check says "allowed"."""

from __future__ import annotations

PLATFORM = "windows"


def permission_required() -> bool:
    """Windows does not ask for a Screen Recording permission."""
    return False


def screen_recording_status(preflight=None) -> bool | None:
    """True = allowed (always on Windows; nothing to grant)."""
    if preflight is not None:
        try:
            result = preflight()
        except Exception:
            return None
        return None if result is None else bool(result)
    return True


def request_screen_recording(request=None) -> bool:
    """Nothing to request on Windows — treated as already granted."""
    if request is not None:
        try:
            return bool(request())
        except Exception:
            return False
    return True


def open_screen_recording_settings(open_fn=None) -> bool:
    """No settings page to open on Windows."""
    return False
