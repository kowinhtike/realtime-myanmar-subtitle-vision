"""Platform backends: one small adapter per OS so the rest of the app stays portable.

The pipeline modules (capture, text_tank, spoken_style, translator, tts_nara synthesis,
web_gui, panel_core) are already cross-platform. Only four things need the OS:

    overlay         the floating watcher frame + 4-row container (AppKit on macOS)
    ocr_english     English OCR (Apple Vision on macOS; RapidOCR planned for Windows)
    audio           WAV playback (AVAudioPlayer / afplay on macOS; winsound planned for Windows)
    permissions     Screen Recording permission (Quartz on macOS; not needed on Windows)

Dispatch:

    import backends
    backends.overlay()        -> backends.overlay_mac      (or overlay_win)
    backends.ocr_english()    -> backends.ocr_english_mac  (or ocr_english_win)
    backends.audio()          -> backends.audio_mac        (or audio_win)
    backends.permissions()    -> backends.permissions_mac  (or permissions_win)
    backends.parent_gone()    -> True when the control panel that spawned the watcher exited

A backend module that does not exist yet raises BackendUnavailable with a pointer to
docs/PLATFORMS.md (the Windows porting checklist).
"""

from __future__ import annotations

import importlib
import sys

from .process import parent_gone

__all__ = [
    "BackendUnavailable",
    "platform_name",
    "overlay",
    "ocr_english",
    "audio",
    "permissions",
    "available",
    "parent_gone",
]


class BackendUnavailable(RuntimeError):
    """This OS does not implement the backend yet (see docs/PLATFORMS.md)."""


_IMPL = {"macos": "mac", "windows": "win", "linux": "linux"}
_KINDS = ("overlay", "ocr_english", "audio", "permissions")


def platform_name(platform: str | None = None) -> str:
    """'macos' | 'windows' | 'linux' | the raw sys.platform value for anything else."""
    platform = sys.platform if platform is None else platform
    if platform == "darwin":
        return "macos"
    if platform.startswith("win"):
        return "windows"
    if platform.startswith("linux"):
        return "linux"
    return platform


def _load(kind: str, platform: str | None = None):
    if kind not in _KINDS:
        raise ValueError(f"unknown backend kind: {kind!r}")
    name = platform_name(platform)
    suffix = _IMPL.get(name)
    if suffix is None:
        raise BackendUnavailable(f"no {kind} backend for platform {name!r} (see docs/PLATFORMS.md)")
    module_name = f"{__name__}.{kind}_{suffix}"
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name:
            raise BackendUnavailable(
                f"the {kind} backend for {name} is not implemented yet (see docs/PLATFORMS.md)"
            ) from exc
        raise


def available(kind: str, platform: str | None = None) -> bool:
    """True when a backend module exists for the platform (it may still fail on use)."""
    if kind not in _KINDS:
        return False
    try:
        _load(kind, platform)
        return True
    except BackendUnavailable:
        return False


def overlay(platform: str | None = None):
    """Floating watcher frame backend: prepare(), frame_class()."""
    return _load("overlay", platform)


def ocr_english(platform: str | None = None):
    """English OCR backend: recognize(), lines_to_text(), supported_languages()."""
    return _load("ocr_english", platform)


def audio(platform: str | None = None):
    """Audio backend: play_audio(path, rate=1.0, stop_event=None), afplay(path, stop_event)."""
    return _load("audio", platform)


def permissions(platform: str | None = None):
    """Screen Recording permission backend (see permissions_mac.py for the API)."""
    return _load("permissions", platform)
