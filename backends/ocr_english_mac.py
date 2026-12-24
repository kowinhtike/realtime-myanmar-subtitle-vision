"""English OCR with Apple's Vision framework (macOS) — thin adapter around ocr.py."""

from __future__ import annotations

PLATFORM = "macos"


def recognize(img, languages=None, fast: bool = False, min_confidence: float = 0.0,
              correction: bool = True):
    """Return recognized text lines with pixel boxes relative to `img`."""
    import ocr

    return ocr.recognize(img, languages=languages, fast=fast,
                         min_confidence=min_confidence, correction=correction)


def lines_to_text(lines) -> str:
    """Join recognized lines into reading order."""
    import ocr

    return ocr.lines_to_text(lines)


def recognize_text(img, **kwargs) -> str:
    """Recognized lines joined in reading order."""
    return lines_to_text(recognize(img, **kwargs))


def supported_languages(fast: bool = False) -> list[str]:
    import ocr

    return ocr.supported_languages(fast)
