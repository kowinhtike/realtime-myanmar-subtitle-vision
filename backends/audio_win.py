"""WAV playback on Windows — NOT IMPLEMENTED YET (see docs/PLATFORMS.md).

Planned: winsound.PlaySound(path, SND_FILENAME) for plain playback, or a small
sounddevice/onnxruntime-free player for rate control and instant stop
(stop_event -> stop the current line, "Latest Subtitle"). Same API as audio_mac.py:

    play_audio(path, rate=1.0, stop_event=None)
    afplay(path, stop_event)
"""

from __future__ import annotations

from . import BackendUnavailable

PLATFORM = "windows"

_MESSAGE = "audio playback is only implemented for macOS so far — Windows player is planned (see docs/PLATFORMS.md)"


def play_audio(path, rate: float = 1.0, stop_event=None) -> None:
    raise BackendUnavailable(_MESSAGE)


def afplay(path, stop_event) -> None:
    raise BackendUnavailable(_MESSAGE)
