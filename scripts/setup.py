#!/usr/bin/env python3
"""One-click setup and first-run check for Realtime Myanmar Subtitle Vision (RMSV).

Run it inside the project virtualenv:

    .venv/bin/python scripts/setup.py            # full setup: models -> translator engine -> permission -> self-test
    .venv/bin/python scripts/setup.py --check    # read-only report (nothing is downloaded or changed)
    .venv/bin/python scripts/setup.py --verify   # only run the end-to-end self-test
    mysub setup                                  # same as the full setup, through the launcher
    mysub check                                  # same as --check

What the full setup does (each step is skipped when it is already done):

  1. Python / venv / Screen Recording permission check
  2. Download the four model folders into models/ (VoxNexus-MT is gated on Hugging Face, so it asks for a token):
       models/burvision/      BurVision-Lite PP-OCRv6 (Burmese OCR)
       models/PaddleOCR/      PaddleOCR source (imported by ocr_burmese.py)
       models/nara-mini-v1/   Nara Mini v1 TTS (shoon)
       models/voxnexus-mt/    VoxNexus-MT-0.6B Q4_0 GGUF + LICENSE / NOTICE / GEMMA_TERMS / SHA256SUMS
  3. Build the translator engine voxnexus-mt-cli into vendor/voxnexus-mt/{bin,lib}
     (cmake + ninja are installed as Python wheels when they are not on PATH)
  4. Self-test: demo.py (BurVision OCR + Nara TTS), translator smoke test, Apple Vision OCR, GGUF checksum

The script is safe to re-run: anything already present is left alone.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---- what has to be where --------------------------------------------------
HF_BURVISION = "htoomyattun/BurVision-Lite-PPOCRv6-v0.1"
HF_NARA = "YeeNyunn/nara-mini-v1"
HF_VOXNEXUS = "voxnexusai/VoxNexus-MT-0.6B-GGUF"
HF_VOX_URL = f"https://huggingface.co/{HF_VOXNEXUS}"
HF_TOKEN_URL = "https://huggingface.co/settings/tokens"
VOX_GGUF = "VoxNexus-MT-0.6B-Q4_0.gguf"
VOX_FILES = (VOX_GGUF, "LICENSE", "NOTICE", "GEMMA_TERMS", "SHA256SUMS")
PADDLEOCR_REPO = "https://github.com/PaddlePaddle/PaddleOCR.git"
ENGINE_REPO = "https://github.com/VoxNexusAI/voxnexus-mt.cpp.git"
ENGINE_TAG = "v0.1.3"

BURVISION_FILES = ("v6small_w1280.yml", "best_accuracy.pdparams", "my_dict_v1_268.txt")
PADDLEOCR_FILES = ("ppocr/__init__.py",)
NARA_FILES = ("synthesize.py", "onnx/shoon/encoder.onnx", "onnx/shoon/decoder.onnx", "onnx/shoon/voice.json")
ENGINE_LIB_GLOBS = ("libvoxnexus-mt*.dylib", "libllama*.dylib", "libggml*.dylib")
ENGINE_RPATH = "@loader_path/../lib"
FIXTURE = "tests/fixtures/subtitle_sample.png"

_MYANMAR = re.compile(r"[\u1000-\u109f]")


class SetupError(RuntimeError):
    """A setup step failed with a message meant for the user."""


@dataclass
class Status:
    key: str
    title: str
    ok: bool
    detail: str = ""
    hint: str = ""
    required: bool = True


# ---- small helpers ---------------------------------------------------------
def run(cmd: list[str], *, check: bool = True, cwd: Path | None = None,
        timeout: float | None = None) -> subprocess.CompletedProcess:
    """Run a command, echoing it first so the user can see what is happening."""
    print("  $ " + " ".join(shlex.quote(str(c)) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=check, cwd=str(cwd) if cwd else None, timeout=timeout)


def missing_files(base: Path, files: tuple[str, ...]) -> list[str]:
    return [name for name in files if not (Path(base) / name).is_file()]


def find_tool(name: str, extra_dirs: tuple[Path, ...] = (), which=None) -> str | None:
    """Locate an executable on PATH first, then in the extra directories (venv bin)."""
    which = which or shutil.which
    found = which(name)
    if found:
        return found
    for directory in extra_dirs:
        candidate = Path(directory) / name
        if candidate.exists():
            return str(candidate)
    return None


def engine_ready(root: Path) -> bool:
    bin_path = Path(root) / "vendor" / "voxnexus-mt" / "bin" / "voxnexus-mt-cli"
    lib_dir = Path(root) / "vendor" / "voxnexus-mt" / "lib"
    return bin_path.is_file() and any(lib_dir.glob("libvoxnexus-mt*.dylib"))


def screen_recording_status(preflight=None) -> bool | None:
    """True = allowed, False = not allowed, None = cannot tell (not macOS / no Quartz)."""
    if preflight is None:
        try:
            from Quartz import CGPreflightScreenCaptureAccess
        except Exception:
            return None
        preflight = CGPreflightScreenCaptureAccess
    try:
        result = preflight()
    except Exception:
        return None
    return None if result is None else bool(result)


def request_screen_recording() -> bool:
    """Ask macOS to show the Screen Recording prompt (the user still has to allow it in Settings)."""
    try:
        from Quartz import CGRequestScreenCaptureAccess
        return bool(CGRequestScreenCaptureAccess())
    except Exception:
        return False


def in_venv() -> bool:
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


# ---- status ----------------------------------------------------------------
def collect_status(root: Path, *, preflight=None, which=None) -> list[Status]:
    root = Path(root)
    models = root / "models"
    statuses: list[Status] = []

    py = ".".join(str(n) for n in sys.version_info[:3])
    py_ok = sys.version_info[:2] == (3, 13)
    statuses.append(Status(
        "python", "Python 3.13", py_ok, py,
        "This project targets Python 3.13 (python3.13 -m venv .venv)." if not py_ok else "",
    ))
    statuses.append(Status(
        "venv", "Virtualenv", in_venv(),
        "active" if in_venv() else f"not active ({sys.executable})",
        "Run it with the project venv: .venv/bin/python scripts/setup.py  (or: mysub setup)",
        required=False,
    ))

    extra = (Path(sys.executable).parent, root / ".venv" / "bin")
    missing_tools = [t for t in ("cmake", "ninja", "git") if not find_tool(t, extra, which)]
    statuses.append(Status(
        "tools", "Build tools", not missing_tools,
        "cmake · ninja · git" if not missing_tools else "missing: " + ", ".join(missing_tools),
        "Only needed to build the translator engine — `mysub setup` installs cmake/ninja automatically.",
        required=False,
    ))

    missing = missing_files(models / "burvision", BURVISION_FILES)
    statuses.append(Status(
        "burvision", "BurVision-Lite OCR", not missing,
        "models/burvision" if not missing else "missing: " + ", ".join(missing),
        "Downloaded from Hugging Face (htoomyattun/BurVision-Lite-PPOCRv6-v0.1, CC-BY-NC-SA-4.0).",
    ))
    missing = missing_files(models / "PaddleOCR", PADDLEOCR_FILES)
    statuses.append(Status(
        "paddleocr", "PaddleOCR source", not missing,
        "models/PaddleOCR" if not missing else "missing: " + ", ".join(missing),
        "git clone --depth 1 https://github.com/PaddlePaddle/PaddleOCR.git models/PaddleOCR",
    ))
    missing = missing_files(models / "nara-mini-v1", NARA_FILES)
    statuses.append(Status(
        "nara", "Nara Mini v1 TTS", not missing,
        "models/nara-mini-v1" if not missing else "missing: " + ", ".join(missing),
        "Downloaded from Hugging Face (YeeNyunn/nara-mini-v1, Apache-2.0).",
    ))
    vox_dir = models / "voxnexus-mt"
    missing = missing_files(vox_dir, VOX_FILES)
    statuses.append(Status(
        "voxnexus", "VoxNexus-MT-0.6B", not missing,
        "models/voxnexus-mt" if not missing else "missing: " + ", ".join(missing),
        f"Gated model — accept the terms at {HF_VOX_URL} and use a Hugging Face token.",
    ))
    ready = engine_ready(root)
    statuses.append(Status(
        "engine", "Translator engine", ready,
        "vendor/voxnexus-mt" if ready else "vendor/voxnexus-mt/bin/voxnexus-mt-cli not built",
        "Built from source with cmake + ninja by `mysub setup`.",
    ))

    screen = screen_recording_status(preflight)
    if screen is True:
        statuses.append(Status("screen", "Screen Recording", True, "allowed"))
    elif screen is False:
        statuses.append(Status(
            "screen", "Screen Recording", False, "not allowed",
            "System Settings → Privacy & Security → Screen Recording → enable Terminal (or your IDE), "
            "then quit and reopen it.",
        ))
    else:
        statuses.append(Status("screen", "Screen Recording", True, "unknown (not checked)", required=False))
    return statuses


def ready(statuses: list[Status]) -> bool:
    return all(s.ok for s in statuses if s.required)


def print_status(statuses: list[Status]) -> None:
    for s in statuses:
        mark = "✓" if s.ok else ("✗" if s.required else "–")
        print(f"  {mark} {s.title:<20} {s.detail}")
        if not s.ok and s.hint:
            print(f"      → {s.hint}")


# ---- Hugging Face ----------------------------------------------------------
def ensure_hf():
    """Import huggingface_hub, installing it into this environment when it is missing."""
    try:
        import huggingface_hub
        return huggingface_hub
    except ImportError:
        print("• installing huggingface_hub (needed to download models)…")
        run([sys.executable, "-m", "pip", "install", "-q", "huggingface_hub"])
        import importlib
        importlib.invalidate_caches()
        import huggingface_hub
        return huggingface_hub


def ensure_hf_token(hf, *, env=None, getpass_fn=None, isatty=None) -> str | None:
    """Return a Hugging Face token from the environment, the stored login, or a prompt."""
    env = os.environ if env is None else env
    getpass_fn = getpass_fn or getpass.getpass
    isatty = sys.stdin.isatty if isatty is None else isatty

    token = env.get("HF_TOKEN") or env.get("HUGGING_FACE_HUB_TOKEN")
    if token:
        return token.strip()
    getter = getattr(hf, "get_token", None)
    if callable(getter):
        try:
            token = getter()
        except Exception:
            token = None
        if token:
            return token
    if not isatty():
        return None
    print()
    print("  VoxNexus-MT is a gated model — you need a free Hugging Face account that has accepted its terms:")
    print(f"    1) open {HF_VOX_URL} and accept the license")
    print(f"    2) create a read token at {HF_TOKEN_URL}")
    token = (getpass_fn("  Hugging Face token (hidden, Enter to skip): ") or "").strip()
    if not token:
        return None
    login = getattr(hf, "login", None)
    if callable(login):
        try:
            login(token=token, add_to_git_credential=False)
        except Exception:
            pass
    return token


def _is_gated_error(exc: BaseException) -> bool:
    names = {cls.__name__ for cls in type(exc).__mro__}
    if names & {"GatedRepoError", "RepositoryNotFoundError"}:
        return True
    status = getattr(getattr(exc, "response", None), "status_code", None)
    return status in (401, 403)


def _gated_message() -> str:
    return (
        "VoxNexus-MT is gated and this account has no access yet.\n"
        f"  1) Open {HF_VOX_URL} and accept the license terms.\n"
        f"  2) Use a Hugging Face read token ({HF_TOKEN_URL}) — run `hf auth login` or pass HF_TOKEN=...\n"
        "  3) Run the setup again."
    )


def download_burvision(root: Path, hf, token: str | None = None) -> None:
    target = Path(root) / "models" / "burvision"
    target.mkdir(parents=True, exist_ok=True)
    print(f"• BurVision-Lite OCR → {target.relative_to(root)}")
    hf.snapshot_download(repo_id=HF_BURVISION, local_dir=str(target), token=token)


def download_nara(root: Path, hf, token: str | None = None) -> None:
    target = Path(root) / "models" / "nara-mini-v1"
    target.mkdir(parents=True, exist_ok=True)
    print(f"• Nara Mini v1 TTS → {target.relative_to(root)}")
    hf.snapshot_download(repo_id=HF_NARA, local_dir=str(target), token=token)


def download_voxnexus(root: Path, hf, token: str | None = None) -> None:
    target = Path(root) / "models" / "voxnexus-mt"
    target.mkdir(parents=True, exist_ok=True)
    print(f"• VoxNexus-MT-0.6B Q4_0 (gated) → {target.relative_to(root)}")
    try:
        for name in VOX_FILES:
            hf.hf_hub_download(repo_id=HF_VOXNEXUS, filename=name, local_dir=str(target), token=token)
    except Exception as exc:
        if _is_gated_error(exc):
            raise SetupError(_gated_message()) from exc
        raise


def clone_paddleocr(root: Path, *, git: str = "git", runner=run) -> None:
    target = Path(root) / "models" / "PaddleOCR"
    if not missing_files(target, PADDLEOCR_FILES):
        return
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"• PaddleOCR source → {target.relative_to(root)}")
    runner([git, "clone", "--depth", "1", PADDLEOCR_REPO, str(target)])


# ---- translator engine -----------------------------------------------------
def cmake_configure_command(src: Path, build: Path, cmake: str = "cmake", ninja: str | None = None) -> list[str]:
    cmd = [
        cmake, "-S", str(src), "-B", str(build), "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DLLAMA_BUILD_TESTS=OFF", "-DLLAMA_BUILD_EXAMPLES=OFF",
        "-DLLAMA_BUILD_SERVER=OFF", "-DLLAMA_CURL=OFF",
    ]
    if ninja:
        cmd.append(f"-DCMAKE_MAKE_PROGRAM={ninja}")
    return cmd


def _copy_entry(src: Path, dst: Path) -> None:
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    if src.is_symlink():
        os.symlink(os.readlink(src), dst)
    else:
        shutil.copy2(src, dst)


def copy_engine_outputs(bin_dir: Path, dest: Path) -> list[str]:
    """Copy voxnexus-mt-cli + its dylibs (keeping symlinks and the executable bit) into vendor/voxnexus-mt."""
    bin_dir, dest = Path(bin_dir), Path(dest)
    out_bin, out_lib = dest / "bin", dest / "lib"
    out_bin.mkdir(parents=True, exist_ok=True)
    out_lib.mkdir(parents=True, exist_ok=True)
    cli = bin_dir / "voxnexus-mt-cli"
    if not cli.is_file():
        raise SetupError(f"build did not produce {cli}")
    _copy_entry(cli, out_bin / "voxnexus-mt-cli")
    copied = ["bin/voxnexus-mt-cli"]
    for pattern in ENGINE_LIB_GLOBS:
        for src in sorted(bin_dir.glob(pattern)):
            _copy_entry(src, out_lib / src.name)
            copied.append(f"lib/{src.name}")
    if not any(name.startswith("lib/libvoxnexus-mt") for name in copied):
        raise SetupError("build did not produce libvoxnexus-mt*.dylib")
    return copied


def add_rpath(binary: Path, rpath: str = ENGINE_RPATH, *,
              install_name_tool: str = "install_name_tool", runner=subprocess.run):
    """Add @loader_path/../lib to the binary; an already-present rpath is fine."""
    res = runner([install_name_tool, "-add_rpath", rpath, str(binary)], capture_output=True, text=True)
    if res.returncode != 0:
        err = (getattr(res, "stderr", "") or "").lower()
        if "duplicate" not in err and "already" not in err:
            raise SetupError(f"install_name_tool failed: {err.strip() or res.returncode}")
    return res


def ensure_build_tools(root: Path, *, find=find_tool, pip_install=None) -> dict[str, str]:
    """Return {cmake, ninja}; install the Python wheels into this venv when they are missing."""
    extra = (Path(sys.executable).parent, Path(root) / ".venv" / "bin")
    tools = {name: find(name, extra) for name in ("cmake", "ninja")}
    if all(tools.values()):
        return tools  # type: ignore[return-value]
    print("• cmake/ninja not found — installing the Python wheels into this environment…")
    if pip_install is None:
        run([sys.executable, "-m", "pip", "install", "-q", "cmake", "ninja"])
    else:
        pip_install()
    tools = {name: find(name, extra) for name in ("cmake", "ninja")}
    missing = [name for name, path in tools.items() if not path]
    if missing:
        raise SetupError("still missing build tools: " + ", ".join(missing) + " — try: brew install cmake ninja")
    return tools  # type: ignore[return-value]


def build_engine(root: Path, *, tag: str = ENGINE_TAG, git: str = "git", runner=run) -> None:
    root = Path(root)
    src = root / "vendor" / "voxnexus-mt.cpp"
    dest = root / "vendor" / "voxnexus-mt"
    if not (src / "CMakeLists.txt").is_file():
        if src.exists():
            shutil.rmtree(src)
        src.parent.mkdir(parents=True, exist_ok=True)
        print(f"• cloning voxnexus-mt.cpp {tag} → {src.relative_to(root)}")
        runner([git, "clone", "--depth", "1", "--branch", tag, ENGINE_REPO, str(src)])
    tools = ensure_build_tools(root)
    build = src / "build"
    runner(cmake_configure_command(src, build, tools["cmake"], tools["ninja"]))
    runner([tools["cmake"], "--build", str(build), "--target", "voxnexus-mt-cli"])
    copied = copy_engine_outputs(build / "bin", dest)
    add_rpath(dest / "bin" / "voxnexus-mt-cli")
    print(f"  ✓ engine installed ({len(copied)} files) → {dest.relative_to(root)}")


# ---- checksum --------------------------------------------------------------
def read_sha256sums(path: Path) -> dict[str, str]:
    sums: dict[str, str] = {}
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return sums
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            sums[parts[-1].lstrip("*")] = parts[0].lower()
    return sums


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        while data := fh.read(chunk):
            digest.update(data)
    return digest.hexdigest()


def verify_gguf_checksum(root: Path) -> tuple[bool, str]:
    vox_dir = Path(root) / "models" / "voxnexus-mt"
    expected = read_sha256sums(vox_dir / "SHA256SUMS").get(VOX_GGUF)
    gguf = vox_dir / VOX_GGUF
    if not expected:
        return True, "no SHA256SUMS entry (skipped)"
    if not gguf.is_file():
        return False, "GGUF file missing"
    got = sha256_of(gguf)
    if got == expected:
        return True, "sha256 OK"
    return False, f"sha256 mismatch: {got[:12]}… != {expected[:12]}… (delete the file and re-run setup)"


# ---- self-test -------------------------------------------------------------
def _tail(text: str, lines: int = 3) -> str:
    rows = [row.strip() for row in (text or "").splitlines() if row.strip()]
    return " | ".join(rows[-lines:])


def _python_snippet(root: Path, code: str, timeout: float = 300) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", code], cwd=str(root), capture_output=True, text=True, timeout=timeout)


def run_verify(root: Path) -> bool:
    """End-to-end self-test: demo.py (OCR + TTS), translator, Apple Vision OCR, GGUF checksum."""
    root = Path(root)
    ok_all = True

    def report(ok: bool, title: str, detail: str = "") -> None:
        nonlocal ok_all
        ok_all = ok_all and ok
        print(f"  {'✓' if ok else '✗'} {title}{' — ' + detail if detail else ''}")

    print("Self-test")

    # 1) demo.py — BurVision OCR on the fixture image + Nara TTS (no playback)
    wav = Path(tempfile.gettempdir()) / "rmsv_setup_demo.wav"
    try:
        res = subprocess.run(
            [sys.executable, str(root / "demo.py"), "--no-speak", "--out", str(wav)],
            cwd=str(root), capture_output=True, text=True, timeout=300,
        )
        ok = res.returncode == 0 and wav.is_file() and wav.stat().st_size > 1000
        report(ok, "OCR + TTS (demo.py)", _tail(res.stdout) if ok else (_tail(res.stderr) or _tail(res.stdout)))
    except subprocess.TimeoutExpired:
        report(False, "OCR + TTS (demo.py)", "timed out")
    finally:
        try:
            wav.unlink()
        except OSError:
            pass

    # 2) translator smoke test
    code = (
        "import translator\n"
        "tr = translator.VoxNexusTranslator()\n"
        "try:\n"
        "    out = tr.translate('Where are you going?')\n"
        "finally:\n"
        "    tr.close()\n"
        "print(out)\n"
    )
    try:
        res = _python_snippet(root, code, timeout=180)
        out = (res.stdout or "").strip()
        ok = res.returncode == 0 and bool(_MYANMAR.search(out))
        report(ok, "Translator (VoxNexus-MT)", out if ok else (_tail(res.stderr) or out or "no output"))
    except subprocess.TimeoutExpired:
        report(False, "Translator (VoxNexus-MT)", "timed out")

    # 3) Apple Vision English OCR (no screen needed — reads the fixture image)
    code = (
        "from PIL import Image\n"
        "import ocr\n"
        f"print(ocr.recognize_text(Image.open({FIXTURE!r})).strip()[:60])\n"
    )
    try:
        res = _python_snippet(root, code, timeout=60)
        ok = res.returncode == 0
        report(ok, "Apple Vision OCR", (res.stdout or "").strip() or ("OK" if ok else _tail(res.stderr)))
    except subprocess.TimeoutExpired:
        report(False, "Apple Vision OCR", "timed out")

    # 4) GGUF checksum
    ok, detail = verify_gguf_checksum(root)
    report(ok, "GGUF checksum", detail)
    return ok_all


# ---- full setup ------------------------------------------------------------
def _step(title: str) -> None:
    print(f"\n{title}")


def full_setup(root: Path, *, preflight=None, engine_tag: str = ENGINE_TAG, skip_verify: bool = False) -> bool:
    root = Path(root)
    print("Realtime Myanmar Subtitle Vision — setup")
    print(f"Project: {root}")
    print(f"Python : {sys.executable} ({'.'.join(str(n) for n in sys.version_info[:3])})")

    if not in_venv():
        raise SetupError(
            "This is not the project virtualenv.\n"
            "  Create it once:  python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt\n"
            "  Then run:        .venv/bin/python scripts/setup.py   (or: mysub setup)"
        )

    # 1) environment + permission
    _step("[1/5] Environment")
    if sys.version_info[:2] != (3, 13):
        print("  ! This project targets Python 3.13 — other versions may fail to install the pinned packages.")
    else:
        print("  ✓ Python 3.13 in the project venv")

    screen = screen_recording_status(preflight)
    if screen is True:
        print("  ✓ Screen Recording is allowed")
    elif screen is False:
        print("  ✗ Screen Recording is NOT allowed yet.")
        request_screen_recording()
        print("    → System Settings → Privacy & Security → Screen Recording → enable Terminal (or your IDE),")
        print("      then quit and reopen Terminal and run `mysub check`.")
    else:
        print("  – Screen Recording could not be checked on this system")

    # 2) models
    _step("[2/5] Models (models/)")
    models = root / "models"
    hf = None
    token = None

    def hf_module():
        nonlocal hf, token
        if hf is None:
            hf = ensure_hf()
            token = ensure_hf_token(hf)
        return hf

    burvision_ok = not missing_files(models / "burvision", BURVISION_FILES)
    if burvision_ok:
        print("  ✓ BurVision-Lite OCR already present")
    else:
        download_burvision(root, hf_module(), token)

    if not missing_files(models / "PaddleOCR", PADDLEOCR_FILES):
        print("  ✓ PaddleOCR source already present")
    else:
        clone_paddleocr(root)

    nara_ok = not missing_files(models / "nara-mini-v1", NARA_FILES)
    if nara_ok:
        print("  ✓ Nara Mini v1 TTS already present")
    else:
        download_nara(root, hf_module(), token)

    vox_missing = missing_files(models / "voxnexus-mt", VOX_FILES)
    if not vox_missing:
        print("  ✓ VoxNexus-MT-0.6B already present")
    else:
        module = hf_module()
        if token is None and not os.environ.get("HF_TOKEN") and not os.environ.get("HUGGING_FACE_HUB_TOKEN"):
            print("  ! No Hugging Face token found — the gated VoxNexus-MT download will probably fail.")
            print(f"    Accept the terms at {HF_VOX_URL}, then run `hf auth login` (or HF_TOKEN=... mysub setup).")
        download_voxnexus(root, module, token)

    # 3) translator engine
    _step("[3/5] Translator engine (vendor/voxnexus-mt)")
    if engine_ready(root):
        print("  ✓ voxnexus-mt-cli already built")
    else:
        git = find_tool("git") or "git"
        build_engine(root, tag=engine_tag, git=git)

    # 4) summary of what is still wrong
    _step("[4/5] Status")
    statuses = collect_status(root, preflight=preflight)
    print_status(statuses)
    if not ready(statuses):
        print("\nSetup is incomplete — fix the ✗ items above and run `mysub setup` again.")
        return False

    # 5) self-test
    _step("[5/5] Self-test")
    if skip_verify:
        print("  – skipped (--skip-verify)")
        verified = True
    else:
        verified = run_verify(root)

    print()
    if verified:
        print("All set! Start the app with:  mysub")
        print("  (web panel → http://127.0.0.1:8765/ ;  check again any time with: mysub check)")
    else:
        print("Setup finished, but some self-test items failed — see the ✗ lines above.")
    return verified


# ---- CLI -------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="setup.py",
        description="One-click setup / first-run check for Realtime Myanmar Subtitle Vision (RMSV).",
    )
    parser.add_argument("--check", action="store_true",
                        help="only report what is installed (nothing is downloaded or changed)")
    parser.add_argument("--verify", action="store_true",
                        help="only run the end-to-end self-test (demo.py, translator, Apple Vision, checksum)")
    parser.add_argument("--skip-verify", action="store_true",
                        help="full setup without the self-test at the end")
    parser.add_argument("--engine-tag", default=ENGINE_TAG,
                        help=f"git tag of voxnexus-mt.cpp to build (default: {ENGINE_TAG})")
    parser.add_argument("--root", default=None, help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None, *, preflight=None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve() if args.root else ROOT

    if args.check:
        print("Realtime Myanmar Subtitle Vision — first-run check")
        print(f"Project: {root}")
        statuses = collect_status(root, preflight=preflight)
        print_status(statuses)
        if ready(statuses):
            print("\nReady — start the app with: mysub")
            return 0
        print("\nNot ready yet — run `mysub setup` to install what is missing.")
        return 1

    if args.verify:
        return 0 if run_verify(root) else 1

    try:
        return 0 if full_setup(root, preflight=preflight, engine_tag=args.engine_tag,
                               skip_verify=args.skip_verify) else 1
    except SetupError as exc:
        print(f"\n✗ {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
