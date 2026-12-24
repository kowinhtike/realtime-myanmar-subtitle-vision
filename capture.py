#!/usr/bin/env python3
"""Grab a fixed rectangle of the screen to PNG on a timer.

Examples:
    python capture.py --select                 # drag the rectangle once, then start
    python capture.py                          # reuse region.json from last time
    python capture.py --region 200,600,900,180 # set the rectangle by hand (pixels)
    python capture.py --interval 3 --count 10  # 10 shots, then exit
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import mss
from PIL import Image

import paths

ROOT = paths.code_root()
REGION_FILE = paths.region_path()
TOGGLE_FILE = paths.toggle_path()  # floating container: position (x, y top-left) + rectangle shown/hidden
DEFAULT_OUT = paths.data_dir() / "captures"
DEFAULT_INTERVAL = 3.0


def _write_json(path: Path, payload: dict) -> None:
    """Write a small JSON file, creating the data folder first (Application Support in the bundle)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def new_session():
    """mss 10+ exposes MSS(); older versions only have mss()."""
    cls = getattr(mss, "MSS", None) or mss.mss
    return cls()


def parse_region(text: str) -> tuple[int, int, int, int]:
    try:
        x, y, w, h = (int(p.strip()) for p in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("region must look like x,y,w,h e.g. 200,600,900,180")
    if w <= 0 or h <= 0:
        raise argparse.ArgumentTypeError("width and height must be positive")
    return x, y, w, h


def save_region(region: tuple[int, int, int, int]) -> None:
    payload = {"region": list(region), "updated": datetime.now().isoformat(timespec="seconds")}
    _write_json(REGION_FILE, payload)


def load_region() -> tuple[int, int, int, int] | None:
    if not REGION_FILE.exists():
        return None
    try:
        data = json.loads(REGION_FILE.read_text())
        x, y, w, h = data["region"]
        return int(x), int(y), int(w), int(h)
    except (ValueError, KeyError, TypeError):
        return None


def _read_toggle_file() -> dict:
    """toggle.json as a dict ({} when missing or unreadable)."""
    if not TOGGLE_FILE.exists():
        return {}
    try:
        data = json.loads(TOGGLE_FILE.read_text())
        return data if isinstance(data, dict) else {}
    except (ValueError, TypeError, OSError):
        return {}


def save_toggle_pos(pos: tuple[int, int]) -> None:
    """Save the floating READ button position (x, y in global top-left screen pixels)."""
    data = _read_toggle_file()
    payload: dict = {"pos": [int(pos[0]), int(pos[1])]}
    if isinstance(data.get("rect"), bool):
        payload["rect"] = data["rect"]
    payload["updated"] = datetime.now().isoformat(timespec="seconds")
    _write_json(TOGGLE_FILE, payload)


def load_toggle_pos() -> tuple[int, int] | None:
    if not TOGGLE_FILE.exists():
        return None
    try:
        data = json.loads(TOGGLE_FILE.read_text())
        x, y = data["pos"]
        return int(x), int(y)
    except (ValueError, KeyError, TypeError):
        return None


def save_rect_visible(on: bool) -> None:
    """Save the RECT switch state (rectangle overlay shown/hidden) into toggle.json."""
    data = _read_toggle_file()
    payload: dict = {}
    try:
        x, y = data["pos"]
        payload["pos"] = [int(x), int(y)]
    except (KeyError, TypeError, ValueError):
        pass
    payload["rect"] = bool(on)
    payload["updated"] = datetime.now().isoformat(timespec="seconds")
    _write_json(TOGGLE_FILE, payload)


def load_rect_visible() -> bool | None:
    """Saved RECT switch state, or None when not saved yet (default: shown)."""
    value = _read_toggle_file().get("rect")
    return value if isinstance(value, bool) else None


def select_region(sct, display: int = 1) -> tuple[int, int, int, int] | None:
    """Show the interactive overlay on `display` (mss monitor index) and return screen pixels.

    Drag to create the rectangle, drag inside to move, drag handles to resize, Enter to confirm.
    """
    from region_picker import pick_region

    mon = sct.monitors[display]
    local = pick_region(mon, sct.monitors[1]["height"])
    if local is None:
        return None
    x, y, w, h = local
    if w < 4 or h < 4:
        return None
    return mon["left"] + x, mon["top"] + y, w, h


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Save a fixed rectangle of the screen to PNG every N seconds.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--select", action="store_true", help="drag-select the rectangle on screen")
    p.add_argument("--display", type=int, default=1, help="display index for --select (see --list-monitors, default 1)")
    p.add_argument("--region", type=parse_region, metavar="X,Y,W,H", help="rectangle in screen pixels")
    p.add_argument("--interval", type=float, default=DEFAULT_INTERVAL, help="seconds between shots (default 3)")
    p.add_argument("--out", default=str(DEFAULT_OUT), help="output folder (default ./captures)")
    p.add_argument("--prefix", default="shot", help="filename prefix (default shot)")
    p.add_argument("--count", type=int, default=0, help="number of shots, 0 = until Ctrl+C")
    p.add_argument("--list-monitors", action="store_true", help="print detected displays and exit")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.interval <= 0:
        raise SystemExit("--interval must be greater than 0")

    with new_session() as sct:
        if args.list_monitors:
            for i, m in enumerate(sct.monitors):
                tag = " (all displays)" if i == 0 else ""
                print(f"display {i}: {m['width']}x{m['height']} at ({m['left']}, {m['top']}){tag}")
            return 0

        if args.select:
            print("Drag a rectangle, move/resize it with the handles, then press Enter (Esc to cancel)...")
            region = select_region(sct, args.display)
            if region is None:
                print("selection cancelled", file=sys.stderr)
                return 1
            save_region(region)
        elif args.region is not None:
            region = args.region
            save_region(region)
        else:
            region = load_region()
            if region is None:
                print(
                    "No region saved yet. Run with --select (drag on screen) "
                    "or pass --region X,Y,W,H.",
                    file=sys.stderr,
                )
                return 2

        out_dir = Path(args.out).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        x, y, w, h = region
        rect = {"left": x, "top": y, "width": w, "height": h}

        print(f"region  : x={x} y={y} w={w} h={h}")
        print(f"interval: {args.interval:g}s")
        print(f"output  : {out_dir}")
        print("Ctrl+C to stop\n")

        warned_black = False
        saved = 0
        next_t = time.monotonic()
        try:
            while args.count == 0 or saved < args.count:
                now = datetime.now()
                name = f"{args.prefix}_{now:%Y%m%d_%H%M%S}_{now.microsecond // 1000:03d}.png"
                path = out_dir / name

                shot = sct.grab(rect)
                img = Image.frombytes("RGB", shot.size, shot.rgb)
                img.save(path)
                saved += 1

                if not warned_black and all(lo == 0 and hi == 0 for lo, hi in img.getextrema()):
                    warned_black = True
                    print(
                        "warning: the captured frame is completely black. "
                        "Screen Recording permission is probably missing for this terminal/IDE "
                        "(System Settings > Privacy & Security > Screen Recording), "
                        "then restart it and run again.",
                        file=sys.stderr,
                    )

                print(f"[{saved:04d}] {name}  {shot.size[0]}x{shot.size[1]}")

                next_t += args.interval
                delay = next_t - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                else:
                    next_t = time.monotonic()
        except KeyboardInterrupt:
            print(f"\nstopped - {saved} screenshots saved in {out_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
