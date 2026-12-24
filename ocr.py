#!/usr/bin/env python3
"""On-device OCR using Apple's Vision framework (free, no API key).

Usage:
    python ocr.py --image frame.png
    python ocr.py --image frame.png --lang en-US --fast
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from dataclasses import dataclass, asdict

import Vision
from Foundation import NSData
from PIL import Image
from Quartz import CGImageSourceCreateImageAtIndex, CGImageSourceCreateWithData


@dataclass
class TextLine:
    text: str
    confidence: float
    left: int
    top: int
    width: int
    height: int


def supported_languages(fast: bool = False) -> list[str]:
    level = (
        Vision.VNRequestTextRecognitionLevelFast
        if fast
        else Vision.VNRequestTextRecognitionLevelAccurate
    )
    langs, _ = Vision.VNRecognizeTextRequest.supportedRecognitionLanguagesForTextRecognitionLevel_revision_error_(
        level, 3, None
    )
    return [str(x) for x in langs]


def _to_cgimage(img: Image.Image):
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    raw = buf.getvalue()
    data = NSData.dataWithBytes_length_(raw, len(raw))
    source = CGImageSourceCreateWithData(data, None)
    return CGImageSourceCreateImageAtIndex(source, 0, None)


def _group_rows(lines: list[TextLine]) -> list[list[TextLine]]:
    """Group boxes that sit on the same visual line, top-to-bottom, left-to-right."""
    rows: list[list[TextLine]] = []
    for line in sorted(lines, key=lambda l: (l.top, l.left)):
        if rows:
            ref = rows[-1][0]
            tolerance = max(4, min(ref.height, line.height) * 0.5)
            if abs(line.top - ref.top) <= tolerance:
                rows[-1].append(line)
                continue
        rows.append([line])
    for row in rows:
        row.sort(key=lambda l: l.left)
    return rows


def recognize(
    img: Image.Image,
    languages: list[str] | None = None,
    fast: bool = False,
    min_confidence: float = 0.0,
    correction: bool = True,
) -> list[TextLine]:
    """Return recognized text lines with pixel boxes relative to `img`."""
    width, height = img.size
    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(_to_cgimage(img), None)
    request = Vision.VNRecognizeTextRequest.alloc().init()
    request.setRecognitionLevel_(
        Vision.VNRequestTextRecognitionLevelFast if fast else Vision.VNRequestTextRecognitionLevelAccurate
    )
    request.setUsesLanguageCorrection_(bool(correction))
    if languages:
        request.setRecognitionLanguages_(list(languages))

    ok, err = handler.performRequests_error_([request], None)
    if not ok:
        raise RuntimeError(f"Vision OCR failed: {err}")

    lines: list[TextLine] = []
    for obs in request.results() or []:
        candidates = obs.topCandidates_(1)
        if not candidates:
            continue
        best = candidates[0]
        confidence = float(best.confidence())
        if confidence < min_confidence:
            continue
        box = obs.boundingBox()
        lines.append(
            TextLine(
                text=str(best.string()),
                confidence=round(confidence, 3),
                left=round(box.origin.x * width),
                top=round((1.0 - box.origin.y - box.size.height) * height),
                width=round(box.size.width * width),
                height=round(box.size.height * height),
            )
        )
    return lines


def lines_to_text(lines: list[TextLine]) -> str:
    """Join recognized lines into reading order."""
    return "\n".join(" ".join(line.text for line in row) for row in _group_rows(lines))


def recognize_text(img: Image.Image, **kwargs) -> str:
    """Recognized lines joined in reading order."""
    return lines_to_text(recognize(img, **kwargs))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OCR an image with Apple Vision.")
    parser.add_argument("--image", required=True, help="path to an image file")
    parser.add_argument("--lang", action="append", help="recognition language, e.g. en-US (repeatable)")
    parser.add_argument("--fast", action="store_true", help="use the fast (less accurate) model")
    parser.add_argument("--min-conf", type=float, default=0.0, help="drop lines below this confidence")
    parser.add_argument("--json", action="store_true", help="print lines as JSON with boxes")
    parser.add_argument("--list-langs", action="store_true", help="print supported languages and exit")
    args = parser.parse_args(argv)

    if args.list_langs:
        print(" ".join(supported_languages(args.fast)))
        return 0

    img = Image.open(args.image)
    lines = recognize(img, languages=args.lang, fast=args.fast, min_confidence=args.min_conf)
    if args.json:
        print(json.dumps([asdict(l) for l in lines], ensure_ascii=False, indent=2))
    else:
        print(lines_to_text(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
