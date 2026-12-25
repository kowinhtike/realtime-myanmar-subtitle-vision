# Platforms — macOS today, Windows next

RMSV runs fully on-device: screen capture → OCR → Text Tank → translation (EN→MY) → spoken
Burmese style → TTS → audio. Almost all of that is already cross-platform Python; only four
things are OS-specific and they live behind small adapters in `backends/`.

## What is already cross-platform

| Module | Does | Notes |
|---|---|---|
| `capture.py` | screen grab + `region.json` / `toggle.json` | `mss` (macOS, Windows, Linux) + Pillow |
| `text_tank.py` | subtitle stabilisation / dedupe / queue | pure Python |
| `spoken_style.py` | spoken Burmese endings before TTS | pure Python |
| `translator.py` | EN→MY with VoxNexus-MT-0.6B | subprocess to `voxnexus-mt-cli` (`.exe` on Windows) |
| `tts_nara.py` (synthesis) | Nara Mini v1 TTS | `onnxruntime` + `misaki` / `espeakng_loader` |
| `ocr_burmese.py` | BurVision-Lite (PaddleOCR) | `paddlepaddle` + OpenCV |
| `panel_core.py` | settings, watcher argv, stdout protocol | stdlib only |
| `web_gui.py` + `web/index.html` | control panel (HTTP + browser UI) | stdlib `http.server` |
| `paths.py` | data / log / model folders | see table below |

## Paths (`paths.py`)

| | git checkout (macOS) | `RMSV.app` (macOS) | Windows app (planned) |
|---|---|---|---|
| code, `web/` | project root | `Contents/Resources/app/` | `<install>\app\` |
| `models/`, `vendor/` | project root | `Contents/Resources/` | `<install>\` |
| `radio.json`, `region.json`, `toggle.json` | project root | `~/Library/Application Support/RMSV/` | `%APPDATA%\RMSV\` |
| `frame.log`, `web_gui.log` | `/tmp/` | `/tmp/` | `%TEMP%\` |

Overrides for tests / portable installs: `RMSV_DATA_DIR`, `RMSV_RESOURCE_ROOT`,
`RMSV_LOG_DIR`, `RMSV_BUNDLED=1|0`.

## Backends (`backends/`)

```python
import backends
backends.overlay()      # floating frame + 6-row container   -> overlay_mac.py / overlay_win.py
backends.ocr_english()  # English OCR                         -> ocr_english_mac.py / ocr_english_win.py
backends.audio()        # WAV playback                        -> audio_mac.py / audio_win.py
backends.permissions()  # Screen Recording permission         -> permissions_mac.py / permissions_win.py
backends.parent_gone()  # watcher orphan check (POSIX ppid==1, Windows OpenProcess)
```

| Backend | API | macOS (done) | Windows (planned) |
|---|---|---|---|
| `overlay` | `prepare()`, `frame_class()`, `mouse_location()` | AppKit `watcher_frame.WatcherFrame` | Tk `overrideredirect` overlay, same 6 rows + callbacks |
| `ocr_english` | `recognize()`, `lines_to_text()`, `recognize_text()`, `supported_languages()` | Apple Vision (`ocr.py`) | RapidOCR (onnxruntime) or `Windows.Media.Ocr` |
| `audio` | `play_audio(path, rate=1.0, stop_event=None)`, `afplay(path, stop_event)` | `AVAudioPlayer` + `afplay` | `winsound.PlaySound` / `sounddevice` with instant stop |
| `permissions` | `permission_required()`, `screen_recording_status()`, `request_screen_recording()`, `open_screen_recording_settings()` | Quartz + System Settings deep link | not required (all return "allowed") |

An unimplemented platform raises `backends.BackendUnavailable` with a pointer to this file.

## Windows porting checklist

1. **Python & wheels** — Python 3.13 x64; `pip install -r requirements.txt`. Check that
   `paddlepaddle==3.2.0`, `onnxruntime`, `opencv-python-headless`, `espeakng-loader` and
   `misaki` have wheels for the target Python; drop the `pyobjc-*` lines (macOS only).
2. **English OCR** — implement `backends/ocr_english_win.py` (same three functions). Each
   returned line needs `.text`, `.confidence`, `.left`, `.top`, `.width`, `.height`.
   `watch.py` only calls `recognize()` + `lines_to_text()`.
3. **Floating frame** — implement `backends/overlay_win.py` as a Tkinter overlay
   (`overrideredirect(True)`, `attributes("-topmost", True)`,
   `attributes("-transparentcolor", ...)`), drawing the rectangle and the 6-row container
   (COLOUR/GET, style, OCR switch, READ, RECT, Latest Subtitle) and calling the same callbacks as
   `watcher_frame.WatcherFrame`; `mouse_location()` returns top-left or `None`.
4. **Audio** — implement `backends/audio_win.py`: plain playback via `winsound.PlaySound`,
   or `sounddevice` for rate control and stopping on `stop_event`.
5. **Translator engine** — build `voxnexus-mt-cli.exe` (cmake + MSVC) into
   `vendor/voxnexus-mt/bin/` with its DLLs in `vendor/voxnexus-mt/lib/`. `translator.py`
   already picks `voxnexus-mt-cli.exe` on Windows.
6. **Launcher & bundle** — the macOS launcher uses `NSApplication` + `WKWebView`; on Windows
   use `pywebview` (Edge WebView2) around the same local web panel, or ship with an installer
   (Inno Setup / MSIX) from `scripts/build_app.py` (Windows section).
7. **Tests** — `python -m unittest discover -s tests`. `tests/test_watcher_frame.py` skips
   itself off macOS; the rest is platform-neutral. `scripts/setup.py` (dev one-click setup)
   is macOS-oriented; the bundled app does not need it.
8. **Licences** — the bundled models keep the same licences on every platform
   (`LICENSES/` in the app, see `README.md` → "AI models & engines").
