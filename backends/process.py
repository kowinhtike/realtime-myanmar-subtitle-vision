"""Process helpers that behave the same on POSIX and Windows."""

from __future__ import annotations

import os
import sys


def parent_gone(ppid: int | None = None, platform: str | None = None) -> bool:
    """True when the control panel that spawned the watcher has exited.

    POSIX  : the child was re-parented to init / launchd (ppid == 1).
    Windows: the recorded parent pid no longer exists (or was re-parented to 0).

    `ppid` and `platform` are injectable for tests.
    """
    platform = sys.platform if platform is None else platform
    ppid = os.getppid() if ppid is None else ppid
    if not platform.startswith("win"):
        return ppid == 1
    if ppid in (0, 1):
        return True
    try:
        import ctypes

        SYNCHRONIZE = 0x00100000
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        handle = kernel32.OpenProcess(SYNCHRONIZE, False, int(ppid))
        if not handle:
            return True  # cannot open it -> the process is gone (or was never ours)
        try:
            # WAIT_OBJECT_0 (0) = the process has exited
            return kernel32.WaitForSingleObject(handle, 0) == 0
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False  # cannot tell -> keep running (never stop the watcher by mistake)
