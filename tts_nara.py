#!/usr/bin/env python3
"""Nara Mini v1 text-to-speech (shoon voice) with cached ONNX sessions.

Model: https://huggingface.co/YeeNyunn/nara-mini-v1  (Apache-2.0)
Local files: models/nara-mini-v1/  (synthesize.py, frontend/, onnx/shoon/)

Usage:
    python tts_nara.py --text "မင်္ဂလာပါ။ ဒီနေ့ ရုပ်ရှင် ကြည့်မယ်။"
    python tts_nara.py --text "Hello" --out speech.wav --no-play
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
NARA_DIR = ROOT / "models" / "nara-mini-v1"
DEFAULT_VOICE = "shoon"
SAMPLE_RATE = 24000
_MYANMAR_RE = re.compile(r"[\u1000-\u109f]")


def _verbalize_english(text: str) -> str:
    """Latin text: expand digits / clock times / money into English words.

    Nara's Burmese number verbalizer would turn "6:45" into Burmese words inside an
    English sentence, and espeak drops bare digits in this pipeline, so English lines
    get their own English number expansion (num2words) before phonemization.
    """
    try:
        from num2words import num2words
    except Exception:
        return text

    def _int_words(raw: str) -> str:
        raw = raw.replace(",", "")
        if "." in raw:
            whole, frac = raw.split(".", 1)
            head = num2words(int(whole)) if whole else "zero"
            tail = " ".join(num2words(int(d)) for d in frac if d.isdigit())
            return f"{head} point {tail}" if tail else head
        return num2words(int(raw))

    def money(m):
        words = _int_words(m.group(1)) + " dollars"
        cents = m.group(2)
        if cents and int(cents) != 0:
            words += " and " + _int_words(str(int(cents))) + " cents"
        return words

    def clock(m):
        hour, minute = int(m.group(1)), m.group(2)
        hour_w = num2words(hour)
        if minute in ("00", "0"):
            return hour_w + " o'clock"
        mins = int(minute)
        if mins < 10:
            return f"{hour_w} oh {num2words(mins)}"
        return f"{hour_w} {num2words(mins)}"

    def percent(m):
        return _int_words(m.group(1)) + " percent"

    def number(m):
        try:
            return _int_words(m.group(0))
        except Exception:
            return m.group(0)

    text = re.sub(r"\$\s?([\d,]+)(?:\.(\d{2}))?", money, text)
    text = re.sub(r"\b(\d{1,2}):(\d{2})\b", clock, text)
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)\s?%", percent, text)
    text = re.sub(r"\d[\d,]*(?:\.\d+)?", number, text)
    return text


def _patch_espeak() -> None:
    """misaki 0.7.x only looks for Homebrew espeak-ng; point it at the bundled library."""
    try:
        import espeakng_loader
        from phonemizer.backend.espeak.wrapper import EspeakWrapper

        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        if hasattr(EspeakWrapper, "set_data_path"):
            EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    except Exception:
        pass


def _split_speech(text: str, limit: int = 200) -> list[str]:
    """Same sentence/clause chunking as the reference synthesize.py."""
    units = []
    for sentence in re.split(r"(?<=[။!?…\n])\s*", text):
        for clause in re.split(r"(?<=၊)\s*", sentence):
            while len(clause) > limit:
                cut = clause.rfind(" ", 0, limit)
                if cut <= 0:
                    cut = limit
                units.append(clause[:cut])
                clause = clause[cut:].strip()
            if clause.strip():
                units.append(clause.strip())
    pieces: list[str] = []
    current = ""
    for unit in units:
        if current and len(current) + 1 + len(unit) > limit:
            pieces.append(current)
            current = unit
        else:
            current = f"{current} {unit}".strip()
    if current:
        pieces.append(current)
    return pieces


class NaraTTS:
    """Loads the shoon ONNX encoder/decoder once; ~1-2 s of audio per short sentence on CPU."""

    def __init__(self, voice: str = DEFAULT_VOICE, nara_dir: Path = NARA_DIR, threads: int = 4):
        _patch_espeak()
        if str(nara_dir) not in sys.path:
            sys.path.insert(0, str(nara_dir))

        import onnxruntime as ort
        import frontend.english as en
        from frontend.my_numbers import verbalize
        from frontend.nara_frontend import phonemize, prepare_names

        # The model card pins misaki 0.9.4 (py<3.13), where EspeakG2P returns (phonemes, tokens).
        # misaki 0.7.x returns a plain string, so normalise the return shape here.
        if not getattr(en, "_nara_compat", False):
            original = en._en_g2p

            def _g2p_compat():
                fn = original()

                def call(text):
                    result = fn(text)
                    return result if isinstance(result, tuple) else (result, None)

                return call

            en._en_g2p = _g2p_compat
            en._nara_compat = True

        self._to_tokens = en.to_tokens
        self._verbalize = verbalize
        self._phonemize = phonemize
        self._prepare_names = prepare_names

        self.model_folder = nara_dir / "onnx" / voice
        self.metadata = json.loads((self.model_folder / "voice.json").read_text(encoding="utf-8"))

        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, threads)
        options.inter_op_num_threads = 1
        self.encoder = ort.InferenceSession(
            str(self.model_folder / "encoder.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.decoder = ort.InferenceSession(
            str(self.model_folder / "decoder.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def synthesize(self, text: str, normalize_numbers: bool = True, speed: float = 1.0) -> np.ndarray:
        """Return float32 mono samples at 24 kHz.

        `speed` > 1 shortens the predicted phoneme durations (natural fast speech,
        same voice pitch) instead of resampling the audio.
        """
        speed = max(0.5, min(2.5, float(speed)))
        if not text.strip():
            raise ValueError("text must contain speech")
        if normalize_numbers:
            # Burmese lines use the Myanmar number verbalizer; Latin-only lines (English
            # subtitles) get English number words instead of Burmese ones.
            text = self._verbalize(text) if _MYANMAR_RE.search(text) else _verbalize_english(text)

        audio: list[np.ndarray] = []
        for piece in _split_speech(text):
            chars = self._phonemize(self._to_tokens(self._prepare_names(piece)))
            tokens = [self.metadata["vocab"][c] for c in chars if c in self.metadata["vocab"]]
            if not tokens:
                raise ValueError(f"no phonemes produced for: {piece!r}")
            if len(tokens) > 508:
                raise ValueError("passage exceeds the phoneme context limit")

            index = int(np.argmin(np.abs(np.asarray(self.metadata["centers"]) - len(tokens))))
            style = np.asarray([self.metadata["styles"][index]], dtype=np.float32)
            durations, prosody, encoded_text = self.encoder.run(
                ["durations", "prosody", "text"],
                {"tokens": np.asarray([[0, *tokens, 0]], dtype=np.int64), "style": style},
            )
            if durations.min() < 1 or not 1 <= durations.sum() <= 20000:
                raise ValueError("invalid predicted duration")

            prosody_seq = np.repeat(prosody, durations[0], axis=2)
            text_seq = np.repeat(encoded_text, durations[0], axis=2)
            if speed != 1.0:
                # time-compress the prosody/text sequence: natural fast speech, same pitch
                total = prosody_seq.shape[2]
                new_len = max(1, int(round(total / speed)))
                idx = np.minimum((np.arange(new_len) * (total / new_len)).astype(np.int64), total - 1)
                prosody_seq = prosody_seq[:, :, idx]
                text_seq = text_seq[:, :, idx]

            samples = self.decoder.run(
                None,
                {"prosody": prosody_seq, "text": text_seq, "style": style},
            )[0].reshape(-1)
            if samples.size < 2400 or not np.isfinite(samples).all():
                raise ValueError("model produced invalid audio")
            if audio:
                audio.append(np.zeros(4800, dtype=np.float32))
            audio.append(samples)

        return np.clip(np.concatenate(audio), -1, 1)

    def speak(
        self,
        text: str,
        out: str | Path | None = None,
        normalize_numbers: bool = True,
        play: bool = True,
        speed: float = 1.0,
    ) -> Path:
        """Synthesize, write a 16-bit 24 kHz WAV, and optionally play it."""
        samples = self.synthesize(text, normalize_numbers=normalize_numbers, speed=speed)
        if out is None:
            handle = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            out_path = Path(handle.name)
            handle.close()
        else:
            out_path = Path(out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_path), "wb") as wav:
            wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
            wav.writeframes((samples * 32767).astype("<i2").tobytes())
        if play:
            play_audio(out_path)
        return out_path


def play_audio(path: str | Path, rate: float = 1.0, stop_event=None) -> None:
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nara Mini v1 TTS (shoon voice).")
    parser.add_argument("--text", required=True, help="text to speak (Burmese and/or English)")
    parser.add_argument("--out", help="output WAV path (default: temp file)")
    parser.add_argument("--voice", default=DEFAULT_VOICE, help="voice id (default shoon)")
    parser.add_argument("--threads", type=int, default=4, help="ONNX CPU threads")
    parser.add_argument("--no-play", action="store_true", help="only write the WAV, do not play it")
    parser.add_argument("--no-normalize-numbers", action="store_true", help="keep digits as digits")
    parser.add_argument("--speed", type=float, default=1.0, help="speech speed factor, 1.3 = 30%% faster (default 1.0)")
    args = parser.parse_args(argv)

    tts = NaraTTS(voice=args.voice, threads=args.threads)
    path = tts.speak(
        args.text,
        out=args.out,
        normalize_numbers=not args.no_normalize_numbers,
        play=not args.no_play,
        speed=args.speed,
    )
    print(f"saved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
