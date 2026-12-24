"""English OCR on Windows — NOT IMPLEMENTED YET (see docs/PLATFORMS.md).

Planned: RapidOCR (onnxruntime, the same runtime Nara TTS already ships) or the built-in
Windows.Media.Ocr (WinRT) behind the same three functions as ocr_english_mac.py:

    recognize(img, languages=None, fast=False, min_confidence=0.0, correction=True)
        -> list of objects with .text, .confidence, .left, .top, .width, .height
    lines_to_text(lines) -> str
    supported_languages(fast=False) -> list[str]
"""

from __future__ import annotations

from . import BackendUnavailable

PLATFORM = "windows"

_MESSAGE = (
    "English OCR (Apple Vision) is macOS-only — the Windows engine (RapidOCR / Windows.Media.Ocr) "
    "is planned, see docs/PLATFORMS.md"
)


def recognize(img, languages=None, fast: bool = False, min_confidence: float = 0.0,
              correction: bool = True):
    raise BackendUnavailable(_MESSAGE)


def lines_to_text(lines) -> str:
    raise BackendUnavailable(_MESSAGE)


def recognize_text(img, **kwargs) -> str:
    raise BackendUnavailable(_MESSAGE)


def supported_languages(fast: bool = False) -> list[str]:
    raise BackendUnavailable(_MESSAGE)
