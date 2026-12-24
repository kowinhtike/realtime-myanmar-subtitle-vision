#!/usr/bin/env python3
"""Offline end-to-end check: fixture image -> BurVision OCR -> Nara Mini TTS (shoon).

Usage:
    python demo.py                 # OCR the sample subtitle, then speak it
    python demo.py --no-speak      # only print OCR text and write demo_speech.wav
    python demo.py --image my.png  # any screenshot / frame with Burmese subtitles
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from PIL import Image

import ocr_burmese
import tts_nara

ROOT = Path(__file__).resolve().parent
DEFAULT_IMAGE = ROOT / "tests" / "fixtures" / "subtitle_sample.png"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default=str(DEFAULT_IMAGE), help="image with subtitle text")
    parser.add_argument("--out", default=str(ROOT / "demo_speech.wav"), help="where to write the WAV")
    parser.add_argument("--no-speak", action="store_true", help="write the WAV but do not play it")
    args = parser.parse_args()

    print(f"[1/2] OCR  {args.image}")
    engine = ocr_burmese.BurVisionOCR()
    t = time.time()
    lines = engine.recognize_lines(Image.open(args.image))
    for line in lines:
        print(f"      ({line.score:.2f}) {line.text}")
    print(f"      {len(lines)} line(s) in {(time.time() - t) * 1000:.0f} ms")

    text = "\n".join(line.text for line in lines).strip()
    if not text:
        print("no text recognised - nothing to speak")
        return 1

    print(f"[2/2] TTS  shoon voice -> {args.out}")
    tts = tts_nara.NaraTTS()
    t = time.time()
    path = tts.speak(text, out=args.out, play=not args.no_speak)
    print(f"      done in {time.time() - t:.2f}s -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
