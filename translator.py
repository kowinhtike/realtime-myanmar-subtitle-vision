#!/usr/bin/env python3
"""English -> Burmese translation with VoxNexus-MT-0.6B (GGUF, T5Gemma 2).

The model runs through the project's own engine `voxnexus-mt-cli` (upstream
llama.cpp does not support the `t5gemma2` architecture yet):

    https://github.com/VoxNexusAI/voxnexus-mt.cpp     (built into vendor/voxnexus-mt)
    https://huggingface.co/voxnexusai/VoxNexus-MT-0.6B-GGUF   (models/voxnexus-mt/)

The CLI is started once and kept alive: one input line on stdin -> one
NUL-terminated translation on stdout (`--output-nul`), so the weights are loaded
(memory-mapped) only once and every subtitle costs just one decode.

Usage:
    tr = VoxNexusTranslator()
    tr.start()                      # optional: load the model in the background
    tr.translate("Where are you going?")   -> "ဘယ်ကိုသွားမှာလဲ။"
    tr.translate_lines("line one\\nline two")
    tr.close()
"""

from __future__ import annotations

import os
import re
import select
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import paths

ROOT = paths.code_root()
DEFAULT_MODEL = paths.models_dir() / "voxnexus-mt" / "VoxNexus-MT-0.6B-Q4_0.gguf"
DEFAULT_BIN = paths.vendor_dir() / "voxnexus-mt" / "bin" / (
    "voxnexus-mt-cli.exe" if sys.platform.startswith("win") else "voxnexus-mt-cli"
)
SOURCE_LANG = "eng_Latn"
TARGET_LANG = "mya_Mymr"

_MYANMAR = re.compile(r"[\u1000-\u109f]")


class TranslationError(RuntimeError):
    """The translator engine failed (missing binary/model, crash, timeout)."""


class VoxNexusTranslator:
    """Persistent `voxnexus-mt-cli` process: English text in, Burmese text out."""

    def __init__(self, model: str | os.PathLike | None = None, binary: str | os.PathLike | None = None,
                 source: str = SOURCE_LANG, target: str = TARGET_LANG, threads: int | None = None,
                 max_output_tokens: int = 256, timeout: float = 30.0):
        self.model = Path(model) if model else DEFAULT_MODEL
        self.binary = Path(binary) if binary else DEFAULT_BIN
        self.source = source
        self.target = target
        self.threads = threads
        self.max_output_tokens = max_output_tokens
        self.timeout = timeout
        self._proc: subprocess.Popen | None = None
        self._buf = bytearray()
        self._lock = threading.Lock()
        self._stderr_tail: deque[str] = deque(maxlen=20)

    # ---- process ----------------------------------------------------------
    def command(self) -> list[str]:
        cmd = [
            str(self.binary), "-m", str(self.model),
            "-s", self.source, "-t", self.target,
            "--output-nul", "--max-output-tokens", str(self.max_output_tokens),
        ]
        if self.threads:
            cmd += ["-th", str(self.threads), "-tb", str(self.threads)]
        return cmd

    def start(self) -> None:
        """Start the engine if it is not running (model load happens in the child)."""
        if self._proc is not None and self._proc.poll() is None:
            return
        if not self.binary.exists():
            raise TranslationError(f"voxnexus-mt-cli not found: {self.binary}")
        if not self.model.exists():
            raise TranslationError(f"VoxNexus model not found: {self.model}")
        try:
            proc = subprocess.Popen(
                self.command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                bufsize=0, cwd=str(ROOT),
            )
        except OSError as exc:
            raise TranslationError(f"cannot start voxnexus-mt-cli: {exc}") from exc
        self._proc = proc
        self._buf.clear()
        threading.Thread(target=self._drain_stderr, args=(proc,), name="voxnexus-stderr", daemon=True).start()

    def _drain_stderr(self, proc: subprocess.Popen) -> None:
        """Keep reading stderr so the child never blocks on a full pipe; remember the tail."""
        try:
            for raw in proc.stderr:
                line = raw.decode("utf-8", "replace").rstrip()
                if line:
                    self._stderr_tail.append(line)
        except Exception:
            pass

    def _stop(self) -> None:
        proc, self._proc = self._proc, None
        self._buf.clear()
        if proc is None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=1)
            except Exception:
                pass
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            try:
                stream.close()
            except Exception:
                pass

    def close(self) -> None:
        with self._lock:
            self._stop()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_exc):
        self.close()

    # ---- protocol ---------------------------------------------------------
    def _read_record(self, timeout: float) -> str:
        """Read one NUL-terminated translation from the child's stdout."""
        fd = self._proc.stdout.fileno()
        deadline = time.monotonic() + timeout
        while True:
            idx = self._buf.find(b"\x00")
            if idx >= 0:
                record = bytes(self._buf[:idx])
                del self._buf[: idx + 1]
                return record.decode("utf-8", "replace")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"no translation after {timeout:g}s")
            ready, _, _ = select.select([fd], [], [], remaining)
            if not ready:
                raise TimeoutError(f"no translation after {timeout:g}s")
            chunk = os.read(fd, 65536)
            if not chunk:
                raise EOFError("voxnexus-mt-cli exited")
            self._buf.extend(chunk)

    def translate(self, text: str) -> str:
        """Translate one line English -> Burmese. Text that already has Myanmar letters is returned as is."""
        line = re.sub(r"\s+", " ", text).strip()
        if not line:
            return ""
        if _MYANMAR.search(line):
            return line
        with self._lock:
            last_exc: Exception | None = None
            for _attempt in range(2):  # one retry after an engine crash/timeout
                try:
                    self.start()
                    self._proc.stdin.write((line + "\n").encode("utf-8"))
                    self._proc.stdin.flush()
                    return self._read_record(self.timeout).strip()
                except (TimeoutError, EOFError, BrokenPipeError, OSError) as exc:
                    last_exc = exc
                    self._stop()
            detail = "; ".join(self._stderr_tail) if self._stderr_tail else ""
            raise TranslationError(f"translation failed: {last_exc}{' — ' + detail if detail else ''}")

    def translate_lines(self, text: str) -> str:
        """Translate an OCR block line by line (each subtitle line on its own, same order).

        Lines with fewer than 2 letters/digits ("S", "p", "♪") are OCR noise, not subtitles:
        translating them turns one stray glyph into a spoken fragment, so they are skipped.
        """
        lines = []
        for line in text.splitlines():
            if len(re.findall(r"[A-Za-z0-9\u1000-\u109f]", line)) < 2:
                continue
            lines.append(self.translate(line))
        return "\n".join(line for line in lines if line)


if __name__ == "__main__":
    # quick check: python translator.py "Where are you going?"
    lines = sys.argv[1:] or ["Where are you going?", "The museum is closed on Mondays."]
    tr = VoxNexusTranslator()
    try:
        for line in lines:
            t0 = time.perf_counter()
            print(f"{line}\n  -> {tr.translate(line)}  ({time.perf_counter() - t0:.2f}s)")
    finally:
        tr.close()
