#!/usr/bin/env python3
"""Burmese + English line OCR with BurVision-Lite PP-OCRv6 v0.1 (PaddleOCR).

Model: https://huggingface.co/htoomyattun/BurVision-Lite-PPOCRv6-v0.1
  - recognizer : models/burvision/{v6small_w1280.yml, best_accuracy.pdparams, my_dict_v1_268.txt}
  - code       : models/PaddleOCR  (pinned commit, provides ppocr.modeling / ppocr.postprocess)
No text detector is used: subtitle lines are split with a simple projection profile,
which is enough for a fixed subtitle band and much lighter than PP-OCRv5 det.

Usage:
    python ocr_burmese.py --image frame.png
    python ocr_burmese.py --image frame.png --json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PIL import Image

import paths
from panel_core import normalize_colour

ROOT = paths.code_root()
MODEL_DIR = paths.models_dir() / "burvision"
PADDLEOCR_DIR = paths.models_dir() / "PaddleOCR"
IMG_H, IMG_W = 48, 1280


@dataclass
class Line:
    text: str
    score: float
    left: int
    top: int
    width: int
    height: int


def pil_to_bgr(img: Image.Image) -> np.ndarray:
    import cv2

    return cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2BGR)


def _ink_mask(gray: np.ndarray, bright: np.ndarray | None = None, fallback: bool = True) -> np.ndarray:
    """Text-pixel mask: bright text on dark/video backgrounds, dark text on light pages.

    `bright` is the colour-class glyph mask (white / yellow / picked colour); when it is
    nearly empty and `fallback` is on, Otsu picks dark-on-light text (e.g. a white page).
    """
    import cv2

    if bright is None:
        bright = gray >= 225
    ink = bright if bright.mean() < 0.5 else gray <= 60
    if fallback and ink.mean() < 0.002:  # nothing convincing -> Otsu fallback
        _, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if gray.mean() >= 127:
            bw = 255 - bw
        ink = bw > 0
    return ink


def _is_text_band(band: np.ndarray) -> bool:
    """Reject background blobs: a text line has several glyph-sized connected components."""
    import cv2

    count, _, stats, _ = cv2.connectedComponentsWithStats(band.astype(np.uint8), 8)
    if count <= 1:
        return False
    band_h = band.shape[0]
    heights = stats[1:, cv2.CC_STAT_HEIGHT]
    widths = stats[1:, cv2.CC_STAT_WIDTH]
    glyphs = (heights >= max(4, 0.2 * band_h)) & (heights <= 1.6 * band_h) & (widths <= 4.0 * band_h)
    return int(glyphs.sum()) >= 3


def _split_lines_fallback(bgr: np.ndarray, min_height: int = 10, colour: str = "auto") -> list[tuple[int, int, int, int]]:
    """Generic projection profile (bright-on-dark or dark-on-light) when no subtitle box is found."""
    import cv2

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    ink = _ink_mask(gray, _text_mask(bgr, None, colour), fallback=(normalize_colour(colour) == "auto"))
    height, width = ink.shape
    row_ink = ink.sum(axis=1)
    active = row_ink >= max(2, int(0.002 * width))

    runs: list[list[int]] = []
    start = None
    for y in range(height):
        if active[y] and start is None:
            start = y
        elif not active[y] and start is not None:
            runs.append([start, y - 1])
            start = None
    if start is not None:
        runs.append([start, height - 1])

    # merge runs separated by a small vertical gap (dots / diacritics)
    bands: list[list[int]] = []
    for run in runs:
        if bands and run[0] - bands[-1][1] <= max(2, int(0.10 * (bands[-1][1] - bands[-1][0] + 1))):
            bands[-1][1] = run[1]
        else:
            bands.append(run)

    boxes: list[tuple[int, int, int, int]] = []
    for y0, y1 in bands:
        if y1 - y0 + 1 < min_height:
            continue
        band_mask = ink[y0 : y1 + 1]
        if not _is_text_band(band_mask):
            continue
        col_ink = band_mask.sum(axis=0)
        cols = np.where(col_ink > 0)[0]
        if len(cols) == 0:
            continue
        x0 = max(0, int(cols[0]) - 6)
        x1 = min(width - 1, int(cols[-1]) + 6)
        boxes.append((y0, y1, x0, x1))
    return boxes


def _subtitle_region(gray: np.ndarray) -> np.ndarray | None:
    """Mask of large dark areas (the translucent subtitle box); None when there is no box."""
    import cv2

    height, width = gray.shape
    dark = (gray < 90).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    region = np.zeros_like(dark)
    found = False
    for k in range(1, count):
        x, y, w, h, area = stats[k]
        if area >= 0.005 * height * width and w >= 0.08 * width and h >= 0.08 * height:
            region[labels == k] = 1
            found = True
    if not found:
        return None
    return cv2.dilate(region, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))).astype(bool)


def _white_mask(bgr: np.ndarray, gray: np.ndarray, tophat: np.ndarray) -> np.ndarray:
    """White / neutral bright glyph pixels (the classic subtitle colour)."""
    b, g, r = (c.astype(np.int16) for c in (bgr[:, :, 0], bgr[:, :, 1], bgr[:, :, 2]))
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    return (gray >= 180) & (chroma <= 40) & (tophat > 30)


def _yellow_mask(bgr: np.ndarray, tophat_v: np.ndarray) -> np.ndarray:
    """Yellow / gold subtitle glyph pixels (pale yellow and deep gold both pass)."""
    b, g, r = (c.astype(np.int16) for c in (bgr[:, :, 0], bgr[:, :, 1], bgr[:, :, 2]))
    v = np.maximum(np.maximum(r, g), b)
    return (
        (v >= 170) & (r >= 180) & (g >= 140)
        & (r - b >= 60) & (g - b >= 50) & (np.abs(r - g) <= 70)
        & (tophat_v > 30)
    )


def _hex_mask(bgr: np.ndarray, colour: str, tophat_v: np.ndarray) -> np.ndarray:
    """Glyph pixels matching a #rrggbb colour picked from the screen (hue + saturation + value).

    A picked white / grey colour (low saturation) uses the white class instead: subtitles are
    anti-aliased, so an exact RGB match would only catch the glyph cores.
    """
    import colorsys

    import cv2

    r8, g8, b8 = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
    th, ts, _tv = colorsys.rgb_to_hsv(r8 / 255.0, g8 / 255.0, b8 / 255.0)
    if ts < 0.25:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_RECT, (21, 21)))
        return _white_mask(bgr, gray, tophat)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)  # H: 0..179 (= degrees / 2), S, V: 0..255
    h, s, v = cv2.split(hsv)
    dh = np.abs(h.astype(np.int16) - int(round(th * 180.0)))
    dh = np.minimum(dh, 180 - dh)  # hue wraps around
    sat_min = max(40, int(round(ts * 255.0 * 0.45)))
    return (dh <= 13) & (s >= sat_min) & (v >= 150) & (tophat_v > 30)


def _text_mask(bgr: np.ndarray, region: np.ndarray | None, colour: str = "auto") -> np.ndarray:
    """Subtitle glyph pixels of the chosen colour class, restricted to the dark subtitle box.

    Video scenery is bright and warm and changes slowly, so it fails the colour tests;
    subtitle text inside the dark box passes them.
      - "auto"   : white OR yellow/gold glyphs (the two common subtitle colours)
      - "white"  : white / neutral glyphs only
      - "yellow" : yellow / gold glyphs only
      - "#rrggbb": glyphs near a colour picked from the screen with the eyedropper
    """
    import cv2

    colour = normalize_colour(colour)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (21, 21))
    tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
    v8 = np.max(bgr, axis=2).astype(np.uint8)
    tophat_v = cv2.morphologyEx(v8, cv2.MORPH_TOPHAT, kernel)
    if colour == "white":
        mask = _white_mask(bgr, gray, tophat)
    elif colour == "yellow":
        mask = _yellow_mask(bgr, tophat_v)
    elif colour == "auto":
        mask = _white_mask(bgr, gray, tophat) | _yellow_mask(bgr, tophat_v)
    else:
        mask = _hex_mask(bgr, colour, tophat_v)
    if region is not None:
        mask &= region
    return mask


def _boxes_from_mask(mask: np.ndarray, min_height: int) -> list[tuple[int, int, int, int]]:
    """Project a cleaned glyph mask into line boxes (top to bottom)."""
    import cv2

    height, width = mask.shape
    # bridge diacritics to their base glyphs so one subtitle line becomes one band
    closed = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 11)))
    row_ink = closed.sum(axis=1)
    active = row_ink >= max(2, int(0.004 * width))

    runs: list[list[int]] = []
    start = None
    for y in range(height):
        if active[y] and start is None:
            start = y
        elif not active[y] and start is not None:
            runs.append([start, y - 1])
            start = None
    if start is not None:
        runs.append([start, height - 1])

    boxes: list[tuple[int, int, int, int]] = []
    for y0, y1 in runs:
        band = mask[y0 : y1 + 1]
        count, labels, stats, _ = cv2.connectedComponentsWithStats(band.astype(np.uint8), 8)
        if count <= 1:
            continue
        band_h = y1 - y0 + 1
        glyphs = []
        for k in range(1, count):
            x, y, w, h, area = stats[k]
            if area < 8 or h < 5 or h > 2.4 * band_h or w > 5 * band_h:
                continue  # specks and oversized scene blobs
            glyphs.append((x, x + w - 1, k))
        if not glyphs:
            continue
        # keep the densest horizontal cluster of glyphs (words are close, scene highlights are far)
        glyphs.sort()
        gap = max(2.2 * band_h, 90)
        clusters: list[list[tuple[int, int, int]]] = []
        current = [glyphs[0]]
        for glyph in glyphs[1:]:
            if glyph[0] - current[-1][1] <= gap:
                current.append(glyph)
            else:
                clusters.append(current)
                current = [glyph]
        clusters.append(current)
        best = max(clusters, key=lambda cl: sum(int(stats[k, cv2.CC_STAT_AREA]) for _, _, k in cl))
        keep = np.zeros_like(band)
        for _, _, k in best:
            keep[labels == k] = 1
        rows = np.where(keep.sum(axis=1) > 0)[0]
        cols = np.where(keep.sum(axis=0) > 0)[0]
        if len(rows) == 0 or len(cols) < 8:
            continue
        ty0, ty1 = y0 + int(rows[0]), y0 + int(rows[-1])
        if ty1 - ty0 + 1 < min_height:
            continue
        if not _is_text_band(keep[rows[0] : rows[-1] + 1]):
            continue
        boxes.append((ty0, ty1, max(0, int(cols[0]) - 6), min(width - 1, int(cols[-1]) + 6)))
    return boxes


def split_lines(bgr: np.ndarray, min_height: int | None = None, colour: str = "auto") -> list[tuple[int, int, int, int]]:
    """Find subtitle line boxes (y0, y1, x0, x1) in reading order (top to bottom).

    Video subtitles are white or yellow/gold text inside a translucent dark box, often over
    bright scenery. We isolate glyph pixels of the chosen colour class ("auto" = white +
    yellow), restrict them to the dark subtitle box, and drop specks and far-away scene
    highlights. Falls back to a generic projection profile for other layouts (e.g. light pages).
    """
    import cv2

    height = bgr.shape[0]
    if min_height is None:
        min_height = max(10, int(0.06 * height))

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    region = _subtitle_region(gray)
    mask = _text_mask(bgr, region, colour).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    clean = np.zeros_like(mask)
    for k in range(1, count):
        if stats[k, cv2.CC_STAT_AREA] >= 8 and stats[k, cv2.CC_STAT_HEIGHT] >= 5:
            clean[labels == k] = 1

    boxes = _boxes_from_mask(clean, min_height) if clean.sum() >= 40 else []
    if not boxes:
        boxes = _split_lines_fallback(bgr, min_height, colour)
    return boxes


class BurVisionOCR:
    """Line recognizer (loads PaddlePaddle once, then ~30 ms per line on Apple Silicon)."""

    def __init__(self, model_dir: Path = MODEL_DIR, paddleocr_dir: Path = PADDLEOCR_DIR):
        import paddle
        import yaml

        self._paddle = paddle
        if str(paddleocr_dir) not in sys.path:
            sys.path.insert(0, str(paddleocr_dir))
        from ppocr.modeling.architectures import build_model
        from ppocr.postprocess import build_post_process

        config = yaml.safe_load((model_dir / "v6small_w1280.yml").read_text(encoding="utf-8"))
        global_cfg = config["Global"]
        global_cfg["character_dict_path"] = str(model_dir / "my_dict_v1_268.txt")
        global_cfg["use_space_char"] = True
        global_cfg["use_gpu"] = False

        self.postprocess = build_post_process(config["PostProcess"], global_cfg)
        char_num = len(self.postprocess.character)
        config["Architecture"]["Head"]["out_channels_list"] = {
            "CTCLabelDecode": char_num,
            "SARLabelDecode": char_num + 2,
            "NRTRLabelDecode": char_num + 3,
        }
        self.model = build_model(config["Architecture"])
        state = paddle.load(str(model_dir / "best_accuracy.pdparams"))
        self.model.set_state_dict(state)
        self.model.eval()

    def _preprocess(self, bgr: np.ndarray) -> np.ndarray:
        import cv2

        height, width = bgr.shape[:2]
        ratio = width / float(height)
        resized_w = min(IMG_W, int(math.ceil(IMG_H * ratio)))
        resized = cv2.resize(bgr, (resized_w, IMG_H)).astype("float32").transpose((2, 0, 1)) / 255.0
        resized = (resized - 0.5) / 0.5
        padded = np.zeros((3, IMG_H, IMG_W), dtype=np.float32)
        padded[:, :, :resized_w] = resized
        return padded

    def recognize_line(self, bgr_crop: np.ndarray) -> tuple[str, float]:
        paddle = self._paddle
        tensor = paddle.to_tensor(self._preprocess(bgr_crop)[None, ...])
        with paddle.no_grad():
            preds = self.model(tensor)
        text, score = self.postprocess(preds)[0]
        return str(text), float(score)

    def recognize_lines(self, img: Image.Image, split: bool = True, colour: str = "auto") -> list[Line]:
        bgr = pil_to_bgr(img)
        height, width = bgr.shape[:2]
        import cv2

        boxes = split_lines(bgr, colour=colour) if split else []
        if not boxes:  # no clean line found -> try the whole crop as one line
            boxes = [(0, height - 1, 0, width - 1)]

        lines: list[Line] = []
        for index, (y0, y1, x0, x1) in enumerate(boxes):
            # room for stacked Burmese diacritics, but never reach into the neighbouring line
            pad = max(3, int(0.30 * (y1 - y0 + 1)))
            pad_top = pad if index == 0 else min(pad, max(2, (y0 - boxes[index - 1][1]) // 2))
            pad_bottom = pad if index == len(boxes) - 1 else min(pad, max(2, (boxes[index + 1][0] - y1) // 2))
            cy0, cy1 = max(0, y0 - pad_top), min(height - 1, y1 + pad_bottom)
            crop = bgr[cy0 : cy1 + 1, x0 : x1 + 1]
            if crop.shape[0] < 4 or crop.shape[1] < 4:
                continue
            # small subtitle text: upscale before the model resizes the line to 48 px height
            if crop.shape[0] < 48:
                crop = cv2.resize(crop, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
            text, score = self.recognize_line(crop)
            if text.strip():
                lines.append(Line(text=text, score=round(score, 3), left=x0, top=y0, width=x1 - x0 + 1, height=y1 - y0 + 1))
        return lines

    def recognize_text(self, img: Image.Image, split: bool = True, min_score: float = 0.0,
                       colour: str = "auto") -> str:
        lines = self.recognize_lines(img, split=split, colour=colour)
        return "\n".join(l.text for l in lines if l.score >= min_score)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Burmese + English OCR with BurVision-Lite PP-OCRv6.")
    parser.add_argument("--image", required=True, help="path to an image file")
    parser.add_argument("--no-split", action="store_true", help="treat the whole image as one line")
    parser.add_argument("--min-score", type=float, default=0.0, help="drop lines below this confidence")
    parser.add_argument("--subtitle-color", default="auto",
                        help="subtitle colour the line splitter looks for: auto (white + yellow/gold, "
                             "default), white, yellow, or #rrggbb picked from the screen")
    parser.add_argument("--json", action="store_true", help="print lines as JSON with boxes")
    args = parser.parse_args(argv)

    engine = BurVisionOCR()
    img = Image.open(args.image)
    lines = engine.recognize_lines(img, split=not args.no_split, colour=args.subtitle_color)
    if args.json:
        print(json.dumps([asdict(l) for l in lines if l.score >= args.min_score], ensure_ascii=False, indent=2))
    else:
        print("\n".join(l.text for l in lines if l.score >= args.min_score))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
