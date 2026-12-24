"""WAV playback on macOS: AVAudioPlayer (low latency, optional rate) with an afplay fallback."""

from __future__ import annotations

import subprocess
import time

PLATFORM = "macos"


def play_audio(path, rate: float = 1.0, stop_event=None) -> None:
    """Play a WAV with AVAudioPlayer (low start-up latency, ~0.15 s) and optional rate.

    `stop_event` (threading.Event): when it is set while playing, playback stops at once
    (the "Latest Subtitle" button cuts off the old line that is still speaking).
    """
    if stop_event is not None and stop_event.is_set():
        return
    try:
        from AppKit import NSURL
        from AVFoundation import AVAudioPlayer

        player, err = AVAudioPlayer.alloc().initWithContentsOfURL_error_(NSURL.fileURLWithPath_(str(path)), None)
        if player is None:
            raise RuntimeError(str(err))
        player.prepareToPlay()
        if rate != 1.0:
            player.setEnableRate_(True)
            player.setRate_(float(rate))
        player.play()
        while player.isPlaying():
            if stop_event is not None and stop_event.is_set():
                player.stop()
                return
            time.sleep(0.01)
        return
    except Exception:
        pass
    if stop_event is not None and stop_event.is_set():
        return
    cmd = ["afplay"]
    if rate != 1.0:
        cmd += ["-r", f"{rate:g}"]
    cmd.append(str(path))
    if stop_event is None:
        subprocess.run(cmd, check=False)
        return
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        if stop_event.is_set():
            proc.terminate()
            try:
                proc.wait(timeout=1)
            except Exception:
                proc.kill()
            return
        time.sleep(0.02)


def afplay(path, stop_event) -> None:
    """Default playback (afplay), stoppable through `stop_event` (the "Latest Subtitle" button)."""
    proc = subprocess.Popen(["afplay", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None and not stop_event.is_set():
        time.sleep(0.02)
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=1)
        except Exception:
            proc.kill()
