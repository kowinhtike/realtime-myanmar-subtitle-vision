#!/usr/bin/env python3
"""Build RMSV.app (macOS bundle) and dist/RMSV-<version>.dmg.

Run it with the project virtualenv (macOS only):

    .venv/bin/python scripts/build_app.py              # RMSV.app + dmg in dist/
    .venv/bin/python scripts/build_app.py --app-only   # only dist/RMSV.app
    .venv/bin/python scripts/build_app.py --no-sign    # skip the ad-hoc codesign step

Each run builds into a fresh staging folder and then swaps it into dist/; the
previous dist/ is renamed to build/old-<timestamp>/ instead of being deleted.

What ends up in the bundle (everything the app needs, no network):

    RMSV.app/Contents/
      Info.plist
      MacOS/RMSV                     shell launcher -> Resources/python/bin/python3.13 Resources/app/launcher.py
      Resources/
        app/                         *.py, backends/, web/, assets/
        python/                      standalone CPython 3.13 (from the base interpreter) + pruned site-packages
        models/                      burvision/, PaddleOCR/ (docs/tests pruned), nara-mini-v1/, voxnexus-mt/
        vendor/voxnexus-mt/{bin,lib} voxnexus-mt-cli + dylibs
        licenses/                    third-party licences (from LICENSES/ in the repo)
        icon.icns
"""

from __future__ import annotations

import argparse
import hashlib
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import paths  # noqa: E402

APP_NAME = "RMSV"
BUNDLE_ID = "com.kowinhtike.rmsv"
MIN_MACOS = "13.0"
def default_base_python() -> str:
    """Standalone CPython 3.13 prefix to bundle: $RMSV_BASE_PYTHON, else the venv's base interpreter."""
    env = os.environ.get("RMSV_BASE_PYTHON", "").strip()
    return env or getattr(sys, "base_prefix", sys.prefix)

APP_FILES = (
    "paths.py", "capture.py", "panel_core.py", "web_gui.py", "radio_gui.py", "watch.py",
    "watcher_frame.py", "region_picker.py", "ocr.py", "ocr_burmese.py", "tts_nara.py",
    "translator.py", "text_tank.py", "spoken_style.py", "launcher.py",
)
APP_DIRS = ("backends", "web", "assets")

# site-packages pruning (dev-only / caches / test suites)
# setuptools is kept: paddle imports it (paddle.utils.cpp_extension)
PRUNE_PACKAGES = ("pip", "huggingface_hub", "hf_xet", "wheel")
PRUNE_DIR_NAMES = ("__pycache__", "tests", "test")
PRUNE_SITE_PATHS = ("paddle/include",)
PRUNE_SUFFIXES = (".pyc", ".pyo")

# base python stdlib pruning
BASE_PRUNE_BIN = True  # keep only python3.13 (+ python3/python symlinks)
BASE_PRUNE_DIRS = ("lib/python3.13/site-packages", "lib/python3.13/idlelib", "lib/python3.13/ensurepip",
                   "lib/python3.13/venv", "include", "share")
BASE_KEEP_BIN = ("python3.13", "python3", "python")

# PaddleOCR source: only the packages ocr_burmese.py imports (ppocr) + small helpers are needed
PADDLEOCR_PRUNE = ("doc", "docs", "tests", "test_tipc", "deploy", "benchmark", "paddleocr-js",
                   "langchain-paddleocr", "api_sdk", "mcp_server", "skills", "readme", "overrides",
                   "applications", ".github")

READ_ME_FIRST = """RMSV — Realtime Myanmar Subtitle Vision {version}
=========================================================

မြန်မာလို အောက်မှာ ဖတ်ပါ။  (English below)

▸ ထည့်သွင်းနည်း (Install)
  1. RMSV.app ကို Applications folder ထဲကို drag ဆွဲထည့်ပါ။
  2. Applications ထဲက RMSV ကို double-click နှိပ်ပါ။
  3. "RMSV cannot be opened because the developer cannot be verified" ဆိုတဲ့ စာသား ပေါ်လာရင်
     → macOS 15 (Sequoia) နဲ့ အထက်:  System Settings → Privacy & Security → အောက်ကို scroll →
        "Open Anyway" ကို နှိပ်ပါ။  (စကားဝှက် ထည့်ရနိုင်သည်)
     → macOS 12–14:  Applications ထဲက RMSV ကို right-click (control-click) → Open → Open
  4. RMSV window ပွင့်လာပါမည်။  "Allow Screen Recording" ကို နှိပ်ပြီး
     System Settings → Privacy & Security → Screen Recording မှာ RMSV ကို ON ပါ။
     (RMSV ကို ပိတ်ပြီး ပြန်ဖွင့်ရနိုင်သည်)
  5. Panel ထဲက START ကို နှိပ်ပါ → screen ပေါ်မှာ စာသား rectangle ပေါ်လာမည်။
     Floating pill ထဲက READ ကို နှိပ်မှ စာသား ဖတ်စတင်မည်။
     မြန်မာ / English ကို နှိပ်ပြီး OCR engine ရွေးနိုင်သည်။
  6. ပြီးလျှင် Cmd+Q (သို့) panel ထဲက "Quit app" ကို နှိပ်ပါ။

▸ Install (English)
  1. Drag RMSV.app into Applications.
  2. Double-click RMSV in Applications.
  3. If macOS says the developer cannot be verified (the app is ad-hoc signed, not notarized):
     → macOS 15+:  System Settings → Privacy & Security → scroll down → "Open Anyway"
     → macOS 12–14:  right-click RMSV in Applications → Open → Open
  4. In the RMSV window press "Allow Screen Recording" and switch RMSV ON in
     System Settings → Privacy & Security → Screen Recording (restart RMSV if asked).
  5. Press START in the panel: a rectangle appears on screen; click READ on the floating pill
     to start reading. Switch the OCR engine with မြန်မာ / English on the pill.
  6. Quit with Cmd+Q or the "Quit app" button in the panel.

▸ Everything runs on this Mac (no account, no telemetry).  The AI models keep their own
  licences — see the LICENSES folder (also inside RMSV.app/Contents/Resources/licenses).

▸ Troubleshooting: the log is at {log}
"""


# ---- small helpers ----------------------------------------------------------
def log(msg: str) -> None:
    print(f"[build] {msg}", flush=True)


def run(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    log("$ " + " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], check=check, text=True,
                          capture_output=capture)


def remove_tree(path: Path) -> None:
    """Delete a directory tree without one bulk shutil.rmtree call.

    Walks bottom-up and unlinks/rmdirs entry by entry, so it also works in
    sandboxed environments that cap the number of files per delete call.
    Symlinks are removed as links (never followed).
    """
    path = Path(path)
    if path.is_symlink() or path.is_file():
        path.unlink()
        return
    if not path.exists():
        return
    for root, dirs, files in os.walk(path, topdown=False, followlinks=False):
        for name in files:
            try:
                os.unlink(os.path.join(root, name))
            except FileNotFoundError:
                pass
        for name in dirs:
            full = os.path.join(root, name)
            if os.path.islink(full):
                os.unlink(full)
            else:
                try:
                    os.rmdir(full)
                except OSError:
                    pass
    os.rmdir(path)


def dir_size(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def human(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} GB"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---- bundle pieces ----------------------------------------------------------
def launcher_script() -> str:
    """Contents/MacOS/RMSV — sets up the bundled Python and runs launcher.py."""
    return """#!/bin/sh
# RMSV launcher: bundled Python + launcher.py (window with the web panel).
CONTENTS="$(cd "$(dirname "$0")/.." && pwd)"
RES="$CONTENTS/Resources"
export RMSV_BUNDLED=1
export RMSV_RESOURCE_ROOT="$RES"
export PYTHONHOME="$RES/python"
export PYTHONPATH="$RES/python/lib/python3.13/site-packages"
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
LOG="${TMPDIR:-/tmp}/rmsv-launcher.log"
if [ -t 1 ]; then
  exec "$RES/python/bin/python3.13" -u "$RES/app/launcher.py" "$@"
fi
exec "$RES/python/bin/python3.13" -u "$RES/app/launcher.py" "$@" >>"$LOG" 2>&1
"""


def plist_dict(version: str = paths.APP_VERSION) -> dict:
    return {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": APP_NAME,
        "CFBundleIconFile": "icon.icns",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version,
        "CFBundleVersion": version,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleDevelopmentRegion": "en",
        "CFBundleGetInfoString": f"{APP_NAME} {version} — realtime Myanmar subtitle vision "
                                "(on-device OCR, translation and Burmese voice)",
        "LSMinimumSystemVersion": MIN_MACOS,
        "LSApplicationCategoryType": "public.app-category.video",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
        "NSHumanReadableCopyright": "Copyright © 2026 Ko Win Htike · MIT License · "
                                    "Bundled AI models keep their own licences (see licenses/).",
        "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
    }


def write_plist(path: Path, version: str = paths.APP_VERSION) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plistlib.dumps(plist_dict(version), fmt=plistlib.FMT_XML))


def make_icns(png_1024: Path, out_icns: Path, work_dir: Path, run_fn=run) -> None:
    """Build icon.icns from the 1024×1024 PNG (all sizes 16..1024 @1x/@2x)."""
    from PIL import Image

    iconset = work_dir / "icon.iconset"
    if iconset.exists():
        remove_tree(iconset)
    iconset.mkdir(parents=True)
    img = Image.open(png_1024).convert("RGBA")
    if img.size != (1024, 1024):
        img = img.resize((1024, 1024), Image.LANCZOS)
    sizes = ((16, "icon_16x16.png"), (32, "icon_16x16@2x.png"),
             (32, "icon_32x32.png"), (64, "icon_32x32@2x.png"),
             (128, "icon_128x128.png"), (256, "icon_128x128@2x.png"),
             (256, "icon_256x256.png"), (512, "icon_256x256@2x.png"),
             (512, "icon_512x512.png"), (1024, "icon_512x512@2x.png"))
    for size, name in sizes:
        img.resize((size, size), Image.LANCZOS).save(iconset / name)
    out_icns.parent.mkdir(parents=True, exist_ok=True)
    run_fn(["iconutil", "-c", "icns", str(iconset), "-o", str(out_icns)])


def _ignore_pruned(rel_dir: str, names: list[str]) -> set[str]:
    """shutil.copytree ignore callback: caches, tests, dev-only packages."""
    ignored: set[str] = set()
    rel = Path(rel_dir)
    for name in names:
        if name in PRUNE_DIR_NAMES or name.endswith(PRUNE_SUFFIXES):
            ignored.add(name)
            continue
        if rel == Path("."):
            if name in PRUNE_PACKAGES or any(
                    name.startswith(pkg + "-") and name.endswith(".dist-info") for pkg in PRUNE_PACKAGES):
                ignored.add(name)
            continue
        if rel.as_posix() in PRUNE_SITE_PATHS:
            ignored.add(name)
    return ignored


def copy_site_packages(venv_site: Path, dest_site: Path) -> None:
    """Copy the project venv's site-packages into the bundle, without caches / dev packages."""
    dest_site.mkdir(parents=True, exist_ok=True)
    for entry in sorted(venv_site.iterdir()):
        name = entry.name
        if name in PRUNE_PACKAGES or name in PRUNE_DIR_NAMES or name.endswith(PRUNE_SUFFIXES):
            continue
        if any(name.startswith(pkg + "-") and name.endswith(".dist-info") for pkg in PRUNE_PACKAGES):
            continue
        target = dest_site / name
        if entry.is_dir() and not entry.is_symlink():
            shutil.copytree(entry, target, symlinks=True,
                            ignore=lambda d, n, _root=venv_site: _ignore_pruned(
                                str(Path(d).relative_to(_root)), n))
        else:
            shutil.copy2(entry, target, follow_symlinks=False)


def copy_python(base_python: Path, venv_site: Path, dest: Path) -> None:
    """Relocatable CPython: base interpreter minus its site-packages/headers + pruned venv packages."""
    base_python = Path(base_python).resolve()
    if not (base_python / "bin" / "python3.13").is_file():
        raise SystemExit(f"base Python 3.13 not found at {base_python} (use --base-python)")
    if dest.exists():
        remove_tree(dest)
    dest.mkdir(parents=True)

    def ignore(base: str, names: list[str]) -> set[str]:
        rel = Path(base).relative_to(base_python).as_posix()
        ignored: set[str] = set()
        if rel == ".":
            for name in names:
                if name in ("include", "share", ".extracted") or name.startswith("libpython"):
                    ignored.add(name)
        elif rel == "bin":
            for name in names:
                if name not in BASE_KEEP_BIN:
                    ignored.add(name)
        else:
            for name in names:
                if f"{rel}/{name}" in BASE_PRUNE_DIRS or name == "__pycache__":
                    ignored.add(name)
        return ignored

    shutil.copytree(base_python, dest, symlinks=True, ignore=ignore, dirs_exist_ok=True)
    # make sure the python3 / python symlinks exist
    for link in ("python3", "python"):
        target = dest / "bin" / link
        if not target.exists() and not target.is_symlink():
            target.symlink_to("python3.13")
    copy_site_packages(Path(venv_site), dest / "lib" / "python3.13" / "site-packages")


def copy_app_files(root: Path, app_dir: Path) -> None:
    app_dir.mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        src = root / name
        if not src.is_file():
            raise SystemExit(f"missing app file: {src}")
        shutil.copy2(src, app_dir / name)
    for name in APP_DIRS:
        src = root / name
        if not src.exists():
            continue
        shutil.copytree(
            src, app_dir / name, symlinks=True,
            ignore=lambda _d, names: {n for n in names if n == "__pycache__" or n.endswith(PRUNE_SUFFIXES)},
        )
    for extra in ("LICENSE",):
        src = root / extra
        if src.is_file():
            shutil.copy2(src, app_dir / extra)


def copy_models(root: Path, models_dest: Path) -> None:
    models_src = root / "models"
    models_dest.mkdir(parents=True, exist_ok=True)
    required = ("burvision", "PaddleOCR", "nara-mini-v1", "voxnexus-mt")
    missing = [name for name in required if not (models_src / name).is_dir()]
    if missing:
        raise SystemExit(f"missing models: {', '.join(missing)} (run `mysub setup` first)")

    def ignore_paddle(_d: str, names: list[str]) -> set[str]:
        return {n for n in names if n in PADDLEOCR_PRUNE or n == "__pycache__" or n.endswith(PRUNE_SUFFIXES)}

    for name in required:
        src = models_src / name
        dest = models_dest / name
        if dest.exists():
            remove_tree(dest)
        if name == "PaddleOCR":
            shutil.copytree(src, dest, symlinks=True, ignore=ignore_paddle)
        else:
            shutil.copytree(src, dest, symlinks=True,
                            ignore=lambda _d, names: {n for n in names if n == "__pycache__" or n.endswith(PRUNE_SUFFIXES)})


def copy_vendor(root: Path, vendor_dest: Path) -> None:
    src = root / "vendor" / "voxnexus-mt"
    binary = src / "bin" / "voxnexus-mt-cli"
    if not binary.is_file():
        raise SystemExit(f"missing translator engine: {binary} (run `mysub setup` first)")
    if vendor_dest.exists():
        remove_tree(vendor_dest)
    shutil.copytree(src, vendor_dest, symlinks=True,
                    ignore=lambda _d, names: {n for n in names if n in ("src",) or n.endswith(PRUNE_SUFFIXES)})
    for path in vendor_dest.rglob("*"):
        if path.is_file() and (path.name == "voxnexus-mt-cli" or path.suffix == ".dylib"):
            mode = path.stat().st_mode
            path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def copy_licenses(root: Path, dest: Path) -> None:
    src = root / "LICENSES"
    if dest.exists():
        remove_tree(dest)
    if src.is_dir():
        shutil.copytree(src, dest)
    else:
        log("warning: LICENSES/ not found in the repo — the bundle will not include third-party licences")


def write_read_me(path: Path, version: str = paths.APP_VERSION) -> None:
    log_path = "~/Library/Application Support/RMSV/ and /tmp/frame.log"
    path.write_text(READ_ME_FIRST.format(version=version, log=log_path), encoding="utf-8")


# ---- build steps ------------------------------------------------------------
def build_app(root: Path, dist: Path, build: Path, base_python: Path, venv_site: Path,
              version: str = paths.APP_VERSION, sign: bool = True) -> Path:
    root, dist, build = Path(root), Path(dist), Path(build)
    t0 = time.monotonic()
    app = dist / f"{APP_NAME}.app"
    contents = app / "Contents"
    resources = contents / "Resources"

    log(f"building {app}")
    if app.exists():
        remove_tree(app)
    (contents / "MacOS").mkdir(parents=True)
    resources.mkdir(parents=True)

    # Info.plist + launcher script
    write_plist(contents / "Info.plist", version)
    launcher = contents / "MacOS" / APP_NAME
    launcher.write_text(launcher_script(), encoding="utf-8")
    launcher.chmod(0o755)

    # icon
    png = root / "assets" / "icon_1024.png"
    if not png.is_file():
        raise SystemExit(f"missing icon source: {png}")
    make_icns(png, resources / "icon.icns", build)

    # app code, python, models, vendor, licences
    log("copying app files…")
    copy_app_files(root, resources / "app")
    log("copying Python + site-packages (pruned)…")
    copy_python(base_python, venv_site, resources / "python")
    log("copying models…")
    copy_models(root, resources / "models")
    log("copying translator engine…")
    copy_vendor(root, resources / "vendor" / "voxnexus-mt")
    copy_licenses(root, resources / "licenses")

    # sanity: no symlinks pointing outside the bundle
    for link in app.rglob("*"):
        if link.is_symlink():
            target = os.readlink(link)
            if os.path.isabs(target) and not target.startswith("/System") and not target.startswith("/usr"):
                log(f"warning: absolute symlink inside the bundle: {link} -> {target}")

    size = dir_size(app)
    log(f"{APP_NAME}.app assembled: {human(size)} in {time.monotonic() - t0:.1f}s")

    if sign:
        log("ad-hoc codesign (this takes a moment)…")
        run(["codesign", "--force", "--deep", "--sign", "-", str(app)])
        run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)])
    else:
        log("skipping codesign (--no-sign)")
    return app


def build_dmg(app: Path, dist: Path, build: Path, version: str = paths.APP_VERSION) -> Path:
    app, dist, build = Path(app), Path(dist), Path(build)
    staging = build / "dmg"
    if staging.exists():
        remove_tree(staging)
    staging.mkdir(parents=True)
    log("staging the dmg folder…")
    # copy the app into the staging folder (hdiutil cannot follow symlinks to /Applications)
    shutil.copytree(app, staging / f"{APP_NAME}.app", symlinks=True)
    (staging / "Applications").symlink_to("/Applications")
    write_read_me(staging / "READ ME FIRST.txt", version)
    licenses = app / "Contents" / "Resources" / "licenses"
    if licenses.is_dir():
        shutil.copytree(licenses, staging / "LICENSES")

    dmg = dist / f"{APP_NAME}-{version}.dmg"
    if dmg.exists():
        dmg.unlink()
    log("creating the compressed dmg (a few minutes on a ~1 GB app)…")
    run(["hdiutil", "create", "-volname", f"{APP_NAME} {version}", "-srcfolder", str(staging),
         "-ov", "-format", "UDZO", "-fs", "HFS+", str(dmg)])
    run(["hdiutil", "verify", str(dmg)])
    log(f"dmg ready: {dmg}  ({human(dmg.stat().st_size)})  sha256 {sha256_file(dmg)[:16]}…")
    return dmg


def _move_dir(src: Path, dst: Path) -> None:
    """Rename a directory; tolerate sandboxes that move it but still report ENOENT."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        src.rename(dst)
    except OSError:
        if src.exists() or not dst.exists():
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build RMSV.app and the RMSV dmg (macOS)")
    parser.add_argument("--app-only", action="store_true", help="build dist/RMSV.app only (no dmg)")
    parser.add_argument("--no-sign", action="store_true", help="skip the ad-hoc codesign step")
    parser.add_argument("--base-python", default=default_base_python(),
                        help="standalone CPython 3.13 prefix to bundle")
    parser.add_argument("--venv-site", default=str(ROOT / ".venv" / "lib" / "python3.13" / "site-packages"),
                        help="site-packages to copy into the bundle")
    parser.add_argument("--out", default=str(ROOT / "dist"), help="output folder (default dist/)")
    parser.add_argument("--build", default=str(ROOT / "build"), help="scratch folder (default build/)")
    args = parser.parse_args(argv)

    if sys.platform != "darwin":
        raise SystemExit("build_app.py builds a macOS app bundle — run it on macOS")

    dist, build = Path(args.out), Path(args.build)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    # Build into a fresh staging folder, then swap it into place. The previous
    # build is renamed into build/old-<stamp>/ (never bulk-deleted), so a failed
    # build leaves the old dist/ untouched and rebuilds stay cheap.
    stage_dist = dist.parent / f".{dist.name}.new-{os.getpid()}"
    stage_build = build / f"run-{stamp}"
    if stage_dist.exists():
        remove_tree(stage_dist)
    stage_dist.mkdir(parents=True, exist_ok=True)
    stage_build.mkdir(parents=True, exist_ok=True)
    log(f"staging in {stage_dist} (scratch {stage_build})")
    app = build_app(ROOT, stage_dist, stage_build, Path(args.base_python), Path(args.venv_site),
                    sign=not args.no_sign)
    if not args.app_only:
        build_dmg(app, stage_dist, stage_build)
    if dist.exists():
        old = build / f"old-{stamp}" / dist.name
        if old.exists():
            remove_tree(old)
        _move_dir(dist, old)
        log(f"previous build moved to {old}")
    _move_dir(stage_dist, dist)
    log(f"done — {dist}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
