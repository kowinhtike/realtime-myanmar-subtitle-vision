# Realtime Myanmar Subtitle Vision

**Realtime screen subtitles read aloud in Burmese — on macOS**

![Tests: 375 passed](https://img.shields.io/badge/tests-375%20passed-brightgreen.svg)
![Platform: macOS Apple Silicon](https://img.shields.io/badge/platform-macOS%20Apple%20Silicon-black.svg)
![Python 3.13](https://img.shields.io/badge/Python-3.13-blue.svg)
![Local only](https://img.shields.io/badge/100%25-local%20%C2%B7%20no%20cloud-success.svg)
![UI: Web + Tk](https://img.shields.io/badge/UI-Web%20%2B%20Tk-orange.svg)
[![Website: live landing page](https://img.shields.io/badge/website-live%20landing%20page-00c878.svg)](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/)

**မြန်မာဘာသာ:** [README.md](README.md)

**Realtime Myanmar Subtitle Vision** (short: **RMSV**) watches a rectangle on your screen, OCRs whatever
subtitle text appears there (movie, YouTube, Telegram, Zoom — any app), keeps it in a Text Tank, translates
English text **once** to Burmese right before TTS, and speaks every line with a natural **Burmese voice**
(Nara Mini v1, `shoon`). You control it from a **web panel** (`http://127.0.0.1:8765/`) or the **Tk panel**
("Subtitle Radio"). Everything runs locally on your Mac — no account, no cloud.

![RMSV project preview — a video subtitle captured by the rectangle and read aloud in Burmese, with the floating pill at the bottom right](docs/shot-preview.jpg)

*Project preview — RMSV reads the subtitle inside the rectangle aloud in Burmese (the pill at bottom right: COLOUR/GET · Line/Phrase · မြန်မာ/English · READ · RECT · Latest Subtitle). See the App UI picture under [Web panel](#2-web-panel-http1270018765).*

| ① YouTube · English subtitle | ② Telegram · Korean drama · မြန်မာ subtitle |
|---|---|
| ![RMSV in real use — a YouTube video with English subtitles read by English OCR and spoken in Burmese](docs/shot-real.jpg) | ![RMSV in real use — a Korean drama in Telegram with မြန်မာ subtitles read by မြန်မာ OCR (BurVision) and spoken in Burmese](docs/shot-real-my.jpg) |
| **English OCR** (Apple Vision) → VoxNexus-MT → Burmese voice | **မြန်မာ OCR** (BurVision) → Burmese voice (no translation needed) |
| **③ YouTube · word-by-word auto-captions (Elon Musk)** | **④ YouTube · creator-uploaded captions · မြန်မာ subtitle (WWDC24)** |
| ![RMSV in real use — an Elon Musk video with word-by-word YouTube auto-captions read by English OCR](docs/shot-real-words.jpg) | ![RMSV in real use — a WWDC24 video with creator-uploaded Burmese captions read by မြန်မာ OCR (BurVision)](docs/shot-real-wwdc.jpg) |
| **English OCR** → VoxNexus-MT → Burmese voice | **မြန်မာ OCR** (BurVision) → Burmese voice (no translation needed) |

*Four kinds of real usage — whatever subtitle is on screen, **မြန်မာ or English**, RMSV reads it aloud in Burmese: ① a YouTube video with English subtitles · ② a Korean drama in Telegram with မြန်မာ subtitles · ③ word-by-word YouTube auto-captions (Elon Musk) · ④ creator-uploaded မြန်မာ captions (WWDC24). More → [Website (Burmese/English)](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/)*

```
screen rectangle → OCR → Text Tank → translate at TTS → Burmese speech
  (overlay frame)   (2 engines)  (dedupe)  (VoxNexus-MT)   (Nara Mini v1 · shoon)
```

---

## 📦 macOS App (.dmg): for non-developers

Python, all models and the translator engine are bundled inside the app — no installs, no internet needed at runtime.

🌐 **Website (Burmese/English — screenshots, guide, FAQ):** [**https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/**](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/)

1. [**Download `RMSV-1.0.0.dmg` from GitHub Releases**](https://github.com/kowinhtike/realtime-myanmar-subtitle-vision/releases/latest)
2. Double-click `RMSV-1.0.0.dmg`, then drag **RMSV.app** into the **Applications** folder in the window that opens.
3. Double-click **RMSV** in Applications.
4. If macOS says the developer cannot be verified (the app is ad-hoc signed, not notarized — this is expected, not a virus):
   - **macOS 15 (Sequoia) and later:** System Settings → **Privacy & Security** → scroll down → **Open Anyway** → enter your password → **Open**
   - **macOS 12–14:** right-click (control-click) RMSV in Applications → **Open** → **Open**
5. The RMSV window (a native window showing the web panel) opens. In the setup banner press **Allow Screen Recording** →
   switch **RMSV** ON in **System Settings → Privacy & Security → Screen Recording** → press **Re-check** in the panel
   (if needed, quit and reopen RMSV).
6. Press **START**: a rectangle and a floating pill appear on screen; click **READ** on the pill to start reading.
   Pick the subtitle style with **Line | Phrase** on the pill's top row and the OCR engine with
   **မြန်မာ | English** on the second row.
7. Quit with **Cmd+Q** or the **Quit app** button in the top-right of the panel.
   New here? The **Guide** button (next to About) opens a Burmese step-by-step guide (6 steps + tips); it also opens by itself on first run and stays closed after that.
   The gold-outlined **ကော်ဖီတိုက်ရန်** button (tea-cup icon, between Guide and Start listening) opens the optional tip page in a new browser tab.

- Settings/data: `~/Library/Application Support/RMSV/` (`radio.json`, `region.json`, `toggle.json`) · log: `/tmp/frame.log`
- Licences: the **About** button in the app, the `LICENSES/` folder in the dmg, or `RMSV.app/Contents/Resources/licenses/`
- Enjoying it? **☕ [Buy me a coffee](https://donate-win.netlify.app/)** (KBZPay / Aya Pay / WavePay / MMQR) — or the gold **ကော်ဖီတိုက်ရန်** button in the top bar — purely voluntary, nothing is unlocked.

---

## 🪟 Windows App (.zip): Windows 10/11 (64-bit)

Python, all models and the translator engine are bundled inside the zip — no installs, no internet needed at runtime.

1. [**Download `RMSV-1.0.0-win64.zip` (~876 MB) from GitHub Releases**](https://github.com/kowinhtike/realtime-myanmar-subtitle-vision/releases/download/v1.0.0/RMSV-1.0.0-win64.zip)
2. Unzip it and copy the whole **`RMSV`** folder to your PC (e.g. `C:\RMSV`). Keep `RMSV.exe` next to the `app / python / models / vendor` folders.
3. Double-click `RMSV.exe`. Windows SmartScreen may say **"Windows protected your PC"** (the app is not code-signed yet) → **More info** → **Run anyway**.
4. Press **Start listening** → a rectangle and floating pill appear → click **READ** on the pill. **COLOUR/GET · Line | Phrase · မြန်မာ | English** work the same as on macOS (see the [Guide](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/#guide)).
5. Quit with **Quit app** in the panel or by closing the window.

- Settings/data: `%APPDATA%\RMSV\` · logs: `%TEMP%\frame.log`, `%TEMP%\web_gui.log`, `%TEMP%\RMSV-launcher.log`
- Licences: the **About** button in the app, or the `licenses/` folder in the zip
- Developer: **Ko Win Htike** (kowinhtike)
- Build it yourself → [Build the macOS app](#-build-the-macos-app) · Landing page: [**https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/**](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/) ·
  Windows porting: [`docs/PLATFORMS.md`](docs/PLATFORMS.md)

---

## Table of contents

| Section | What you will find |
|---|---|
| [macOS App (.dmg)](#-macos-app-dmg-for-non-developers) | download + install (no developer tools needed) |
| [Windows App (.zip)](#-windows-app-zip-windows-1011-64-bit) | download + install for Windows 10/11 (64-bit) |
| [Build the macOS app](#-build-the-macos-app) | build `.app` + `.dmg` with `scripts/build_app.py` |
| [Highlights](#-highlights) | What makes it different |
| [Requirements](#-requirements) | macOS, Python, disk, permissions |
| [Quick start](#-quick-start) | install → models → run |
| [Usage](#-usage) | frame, web panel, OCR engines, READ toggle |
| [How it works](#-how-it-works) | pipeline in detail |
| [AI models & engines](#-ai-models--engines) | download / build steps, licenses |
| [Project structure](#-project-structure) | what each file does |
| [Configuration](#-configuration) | `radio.json`, `region.json`, `toggle.json` |
| [Web API](#-web-api) | `/api/state`, `/api/start`, `/api/read`, `/api/settings` … |
| [CLI reference](#-cli-reference) | `web_gui.py`, `radio_gui.py`, `watch.py` flags |
| [Tests](#-tests) | how to run the 375 tests |
| [Troubleshooting](#-troubleshooting) | symptom → fix table |
| [Privacy & security](#-privacy--security) | local-only, LAN caveat |
| [Limitations & roadmap](#-limitations--roadmap) | what is not done yet |
| [License & credits](#-license--credits) | all third-party licenses |

---

## ✨ Highlights

- **Any subtitle on screen** — browsers, video players, Telegram, Zoom. It never hooks into the app; it only
  reads the rectangle you choose.
- **Always a Burmese voice** — English subtitles are translated to Burmese with VoxNexus-MT-0.6B and spoken by
  Nara Mini v1 (`shoon`). Burmese subtitles are read directly. READ AS is fixed to Burmese and hidden from the
  panels.
- **Spoken-style Burmese** — right before TTS, literary `သည်။` sentence endings from the translator are rewritten
  to spoken Burmese, picking at random between `ပါတယ်။` and `တယ်။` (`ဖြစ်သည်။` → `ဖြစ်ပါတယ်။` / `ဖြစ်တယ်။`;
  `…ပါသည်။` always → `…ပါတယ်။`), so it sounds like speech, not reading aloud, and does not get monotonous.
- **Two OCR engines** — English: **Apple Vision** (`en-US`, ~60 ms, accurate) · Burmese: **BurVision-Lite
  PP-OCRv6** (PaddleOCR, 268-character Burmese + English dictionary). You pick the engine in the panel.
- **Two subtitle styles — Line / Phrase** — pick the style that matches the captions you are
  reading and switch it **live** while running (no restart, READ unchanged, queue and repeat memory kept).
  **Line** (default) = full-line subtitles (video-embedded subtitles, SRT, Telegram, creator captions:
  the whole frame is one subtitle, read after 2 frames) · **Phrase** = rolling YouTube auto-captions
  (phrases arriving one after another, a lower line filling up and scrolling to the top): the tank collects the
  whole sentence and reads it when it ends (English `. ! ? …`, Burmese `။ ၊`).
  Choose it from **Subtitle style** in the panel or **Line | Phrase** on the pill (stdin `style X`, `--style X`,
  log `[style] subtitle style …`).
- **Subtitle colour — white / yellow (Auto · White · Yellow · GET eyedropper)** — the text colour Burmese OCR looks
  for. **Auto** (default) = reads both white and yellow/gold subtitles (previously only white was searched, so
  yellow movie subtitles were skipped) · **White** = white only · **Yellow** = yellow/gold only · **GET** = pick the
  subtitle colour straight off the screen with an eyedropper (macOS colour loupe) and use that colour (`#rrggbb`).
  Choose it from **Subtitle colour** in the panel or the pill's top row **COLOUR** (left click = cycle Auto → White
  → Yellow · right **GET** = loupe) — switched live, no restart, READ/queue kept (stdin `color X` / `pick`,
  `--subtitle-color X`, log `[color] subtitle colour …`). Not needed for Apple Vision (English).
- **Pause = silence** — switching READ off silences immediately: queued / held text is dropped, the line playing is
  cut off, and no old text is spoken while paused; READ on reads the subtitle on screen fresh.
- **No repeated speech** — the Text Tank checks OCR stability / duplicates, so each subtitle line is spoken once.
  A line without closing punctuation is held until it was stable for 2 frames (or flushed when it vanishes).
  There is one tank with a per-style completion policy, not one tank per style.
- **READ button (floating on screen)** — after you press Start, the frame appears immediately and a small floating
  container floats next to it with six rows: **COLOUR** (top row — left **click** = cycle Auto → White → Yellow,
  right **GET** = pick the subtitle colour on screen with the eyedropper; live, no restart), **Line | Phrase**
  (**click** = switch the subtitle style live, green = active, no restart), **မြန်မာ | English** (**click** = switch the OCR engine;
  the chosen engine is green, the setting is saved and the watcher restarts), **READ** (**click** = reading on/off,
  green = reading · amber = paused), **RECT** (a small switch that **shows/hides the rectangle overlay** — when
  hidden it is completely invisible and clicks pass straight through to the video) and **Latest Subtitle**
  (**click** = clear old / misread
  text from the tank and speaker, cutting off the line that is still speaking, so the next subtitle starts fresh —
  handy when switching windows made OCR read the wrong text). **Drag** the container to move it anywhere on any
  monitor (its place is saved in `toggle.json`). The watcher starts **paused** (no OCR) until READ is switched on,
  giving you time to switch back to your video. The web page's READ popup / `R` key, the Latest Subtitle button /
  `C` key and the Tk READ checkbox + Latest Subtitle button mirror the same controls (handy from a phone).
- **Web control panel** — production UI (status pill, Now reading, Controls, Text tank, Watcher log), and it
  works from your phone (`--host 0.0.0.0`). The Tk panel ("Subtitle Radio") is also available — both share
  `radio.json` and `panel_core.py`.
- **Resilient** — crash auto-restart (up to 3 tries), parent watchdog (no orphan processes), SIGTERM shutdown in
  ~0.1 s, synchronous restart when settings change.
- **100% local** — once the models are downloaded, no internet is needed. No text or audio leaves your Mac.
- **One-click setup** — `.venv/bin/python scripts/setup.py` (or `mysub setup`) downloads the four model folders
  from Hugging Face (asking for a token for the gated VoxNexus-MT), builds the translator engine, checks Screen
  Recording and runs a self-test (`demo.py`, translator, Apple Vision, GGUF checksum). `mysub check` prints a
  read-only status report at any time.
- **375 automated tests** — stdlib unittest suite that runs without models.

---

## 📋 Requirements

> **For the `.dmg` app:** you do not need Python, disk space for models or any build tools — just macOS 13+ (Apple Silicon)
> and the **Screen Recording** permission. Everything below is for running/building from source.

| Item | Requirement |
|---|---|
| **OS** | macOS on **Apple Silicon** (arm64) — tested on macOS 27.2 (arm64) |
| **Python** | 3.13 (the project `.venv` uses 3.13.12) |
| **Disk** | ~2 GB — models ~0.7 GB + `.venv` ~0.9 GB + built translator engine ~0.3 GB (the source tree can be deleted after building) |
| **System permission** | **Screen Recording** — System Settings → Privacy & Security → Screen Recording: allow Terminal (or your IDE) |
| **Tools (build only)** | `cmake`, `ninja` (`brew install cmake ninja`) — to build the translator engine |
| **Internet** | Only to download models; not needed at runtime |

---

## 🚀 Quick start

```bash
# 1) clone + virtualenv + dependencies
git clone https://github.com/kowinhtike/realtime-myanmar-subtitle-vision.git
cd realtime-myanmar-subtitle-vision
python3.13 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 2) one-click setup (one-time): models + translator engine + permission check + self-test
.venv/bin/python scripts/setup.py
#    or, after linking mysub:   mysub setup        (status only: mysub check)
#    manual steps → "AI models & engines" below

# 3) run — the web panel opens at http://127.0.0.1:8765/
.venv/bin/python -u web_gui.py --autostart

# 4) (optional) build the macOS app + dmg → dist/RMSV.app + dist/RMSV-1.0.0.dmg
.venv/bin/python scripts/build_app.py
```

- **First time?** `mysub setup` (or `.venv/bin/python scripts/setup.py`) installs the models and the translator
  engine, checks Screen Recording and runs a self-test; `mysub check` only reports. Safe to re-run — it skips
  whatever is already there.
- **From any terminal**: `ln -sf "$PWD/mysub" ~/.local/bin/mysub` (once) → then just type `mysub` from anywhere to
  start the server and open the browser (details → [Terminal command — `mysub`](#6-terminal-command--mysub)).
- From Finder, double-click **`Start Subtitle Radio Web.command`** (web panel + autostart).
- `--no-open` skips the browser; `--port 8800` uses another port; `--host 0.0.0.0` exposes the panel to your
  phone on the same Wi-Fi (prints the LAN URL).
- To stop: press **Stop** in the page, or stop the server with
  `pkill -f "^\.venv/bin/python -u web_gui.py"` (this also stops the watcher child).
- Tk panel instead: `.venv/bin/python -u radio_gui.py --autostart` (do not autostart both at the same time —
  you would get two watchers).
- Run the tests: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests` → 375 tests OK.

---

## 🖥 Usage

### 1. Overlay frame

- Pressing Start shows a frame on screen. **Move**: press anywhere **inside the rectangle** and drag (the cursor
  turns into a grabbing hand). **Resize**: drag a corner/edge handle.
- The frame is vivid while the cursor moves on it or while dragging, and fades to a faint 0.25 outline after 3 s
  idle. The **RECT** switch at the bottom of the floating READ container hides the rectangle completely (opacity 0
  and click-through) and shows it again — capture keeps running on the same region either way. Hiding it is handy
  when you are clicking around the video: a visible rectangle swallows clicks over its area.
- **Esc** stops the watcher. Every move/resize saves `region.json` (reused next time). The frame can live on any
  monitor and stays visible across Spaces.
- **Floating READ container (on screen):** when the frame appears, a small container shows up at the bottom-right
  of the frame's monitor — top row **COLOUR** (left **click** = cycle Auto → White → Yellow, right **GET** =
  eyedropper loupe to pick the subtitle text on screen — 2 or 1 dots show the current colour, the label shows
  Auto/White/Yellow/#ffe000), then **Line | Phrase** (**click** = switch the subtitle style live, green = active),
  then **မြန်မာ | English** (**click** = switch the OCR engine, green = active), then **READ** (**click** = READ on/off, green = reading · amber = paused), **RECT** (**click** the switch =
  show/hide the rectangle overlay, green = shown · grey = hidden), bottom row **Latest Subtitle** (**click** = clear
  old / misread text and get ready for the next subtitle), **drag** anywhere
  on it = move it (the cursor turns into a hand; any monitor; the place and the RECT state are saved in
  `toggle.json`). Like the frame it floats above every app on all Spaces and never fades.
- ⚠️ Keep the frame over the **subtitle area**, not over the web panel — otherwise OCR reads the panel's own text.

### 2. Web panel (`http://127.0.0.1:8765/`)

![RMSV App UI — web panel: Now reading, Controls, Text Tank, Watcher log, and the top bar with About · Guide · ကော်ဖီတိုက်ရန် · Stop listening](docs/shot-panel.jpg)

*App UI — the control panel (Now reading · Controls · Text Tank · Watcher log) with About · Guide · the gold ကော်ဖီတိုက်ရန် tip button · Start/Stop listening in the top bar.*

| Section | What it does |
|---|---|
| **Top bar** | Status pill (colour + text), uptime, **Start / Stop** button (Space key also works) |
| **READ popup** | Floating toggle at the bottom-right of the page — mirrors the on-screen READ button (handy from a phone): **ON** (green) = read the rectangle · **OFF** (amber) = paused. The `R` key also works |
| **Now reading** | SPEAKING (line being spoken), **HEARD BY OCR** (raw OCR text), **SPOKEN IN BURMESE** (translation) |
| **Controls** | Speech speed (1.2×–1.6×, 0.5–3.0 via API) · OCR rate (1–10 fps) · OCR engine (**Burmese** / **English**) · Subtitle style (**Line** / **Phrase**, live) · Subtitle colour (**Auto** / **White** / **Yellow**, live + **Get colour** eyedropper) · Slow OCR when idle |
| **Text tank** | Ready to read · Holding · Playing / next up · Spoken |
| **Watcher log** | Watcher output (colour-coded) · Hide `[tank]` · Copy · ↓ Latest |
| **Footer** | Frame rectangle, "Space = start / stop · R = READ on / off", settings are saved to `radio.json` |

Status pill values:

- `OFF AIR` — not running
- `STARTING…` → `PAUSED — READ is off` — watcher started; the frame and the floating **READ** button are up, but OCR
  does not run until you switch READ on (click the button, or the web popup / `R` key; log: `[gate] reading paused`)
- `ON AIR — listening` / `ON AIR — queued` / `ON AIR — speaking` — READ is on and working (log: `[gate] reading on`)
- `ON AIR — idle (OCR 2s)` — no subtitle for 10 s, OCR slowed to every 2 s (returns to `listening` when text returns)
- `STOPPING…` → `OFF AIR` — stopping

**Control from a phone / another device:**

```bash
.venv/bin/python -u web_gui.py --host 0.0.0.0 --autostart
# open the printed "phone / other device on the same Wi-Fi: http://192.168.x.x:8765/" URL
```

> Anyone on the LAN can reach the panel (there is no login). Use it only on a trusted Wi-Fi.

### 3. Choosing an OCR engine

| OCR engine | Engine used | What happens to the text |
|---|---|---|
| **English** | Apple Vision (`--engine vision --lang en-US`) | Translated to Burmese by VoxNexus-MT → spoken by `shoon` |
| **Burmese** | BurVision-Lite PP-OCRv6 (`--engine burmese`) | Spoken directly in Burmese |

- You choose the engine in the panel or from the **မြန်မာ | English** row (second row) of the floating
  container; there is **no auto-detection** (deliberately not added). Picking one saves `radio.json` and
  synchronously restarts the watcher with the other engine (READ state is kept; log `[ocr] engine english` /
  `[ocr] engine burmese`).
- In English mode `--translate` is **always** passed. READ AS is fixed to Burmese: `"translate": false` in
  `radio.json` is ignored, and `POST /api/settings {"translate": false}` returns HTTP 400.
- Apple Vision cannot read Burmese; BurVision is weak at English — pick the engine for the subtitle language.

### 3b. Subtitle style — Line / Phrase

Screen subtitles come in two shapes: **full lines** (video-embedded subtitles, Telegram, creator captions) and
**word-by-word streams** (YouTube auto-captions). RMSV handles both with two styles. There is **one text tank** —
the style only changes the completion policy (no separate tank per style). (The earlier "Auto" mixed style was
removed; an old `"style": "auto"` in `radio.json` falls back to Line.)

| Style | Best for | How a subtitle is completed |
|---|---|---|
| **Line** (default) | Video-embedded subtitles · SRT · Telegram · creator captions | The whole frame is **one** subtitle block: queued after 2 identical frames, or on the first frame when it ends a sentence with confident OCR; a block without punctuation is flushed when it vanishes. **A queued block is remembered while it stays on screen and is never queued again** (a static caption is read once, not every 10 s) |
| **Phrase** (Phrase mode) | Rolling YouTube auto-captions — phrases arriving one by one, a line completing, a lower line filling up and scrolling to the top | The tank **accumulates the whole sentence** and queues it for TTS when it ends — English OCR: `. ! ? …` (3.5, Mr., U.S., e.g. are not cuts) · Burmese OCR: `။` and `။`. A window with several sentences is split and queued in order. Text without punctuation is flushed when the caption vanishes / the screen goes blank / a new caption starts / it is unchanged for ~1.2 s / it exceeds 25 words (cut at the last comma) — only after 2 frames or one confident frame |

- **Line mode — a visible caption is read once** — once a block is queued the tank remembers it as the block
  still on screen (`_line_committed`): while the same block (or an OCR-jitter variant, similarity ≥ 0.85) stays
  visible it is **never queued again**, however long it stays — a static caption is read once, not again after
  `memory_ttl` (10 s). The memory is dropped when the screen is **blank for 2 consecutive frames** (the caption
  really vanished — the same caption appearing again is read again), when a different block replaces it, on
  **Latest Subtitle** (`clear()`), and on a style switch; a single blank frame (OCR glitch) keeps it.
- **Switch live** while running: **Line | Phrase** on the pill's top row, **Subtitle style** in the panel,
  `POST /api/settings {"style": "stream"}` or stdin `style line`. The watcher is **not restarted**, READ stays as it
  is, and the queue + repeat memory are kept (a line already spoken is not spoken again). The log shows
  `[style] subtitle style line`.
- The choice is saved in `radio.json` (`"style"`) and passed as `--style X` on the next Start.
- The Tk panel has **SUBTITLE STYLE** buttons (Line / Phrase) with the same live switch.
- **Subtitle colour (Burmese OCR) — Auto / White / Yellow / GET eyedropper** — Myanmar subtitles come in white and
  in yellow/gold. The BurVision line splitter used to look only for **white / colourless** glyphs, so yellow movie
  subtitles were skipped. The glyph mask now has two classes — **white** (chroma ≤ 40, gray ≥ 180) and
  **yellow/gold** (V ≥ 170, R ≥ 180, G ≥ 140, R−B ≥ 60, G−B ≥ 50, |R−G| ≤ 70 — pale yellow and gold alike) — and
  **Auto** (default) searches both. **White** / **Yellow** search one class only. **GET** (eyedropper) opens the
  macOS colour loupe (`NSColorSampler`) and takes the pixel colour of the subtitle text you click as `#rrggbb` —
  matched by hue ±26° and compared saturation/brightness (picking white/grey uses the white class).
  Switched live — no restart, READ/queue/repeat memory kept (stdin `color X` / `pick`, `--subtitle-color X`,
  log `[color] subtitle colour …`). Saved in `radio.json` (`"subtitle_color"`). Not needed for Apple Vision
  (English) — Vision reads yellow on its own.
- **Used-text tank (spoken-text ledger)** — before translating/synthesizing, the speaker checks each line against
  the last 10 spoken lines (within 8 s): an exact repeat is skipped, and a line that starts with words already
  spoken keeps only its new tail (log `[dup] skipped:` / `[dup] trimmed:`). This stops Phrase mode from
  saying a sentence twice when OCR misreads it. Short words ("we", "no") are only skipped when they come right after
  being spoken, so a genuine repeat later is still read. Latest Subtitle clears the ledger too.
- **OCR rate for Phrase mode** — **2 fps** (or **1 fps**, now selectable) works best. A fuzzy word/character
  overlap between frames handles OCR misreads, and while the phrase is still on screen the next frame's corrected
  reading replaces the earlier one; at 1 fps a single confident frame is accepted so a sentence never waits a whole
  extra second. Queued sentences join the stream memory, so scrolling never reads them again.

### 4. READ button (when OCR starts)

- Every Start press (web button, Space, `/api/start`, `/api/toggle`, Tk START, `--autostart`) launches the watcher
  with `--start-paused`. The frame and the floating **READ** button appear at once, but the watcher stays
  **paused** — status pill `PAUSED — READ is off`, log `[gate] reading paused`. Nothing is captured or spoken
  during this time.
- **On-screen READ container** (a floating six-row pill like the frame — works on any monitor):
  - **click Line / Phrase** (top row) → switch the subtitle style live (no restart, READ unchanged; log
    `[style] subtitle style line` / `stream`). The panel saves the setting; the queue and the repeat
    memory are kept. Same setting as **Subtitle style** in the web/Tk panels.
  - **click မြန်မာ / English** (second row) → switch the OCR engine (green = active; log `[ocr] engine english` /
    `[ocr] engine burmese`). The panel saves the setting and restarts the watcher with the other engine right
    away — the READ state is kept (ON keeps reading, OFF stays paused). Same setting as OCR ENGINE in the web/Tk
    panels.
  - **click READ** → READ on/off (green = `ON AIR — listening`, log `[gate] reading on` · amber = `PAUSED — READ is
    off`, log `[gate] reading paused`). **READ off means silence at once**: the speaker waits while READ is off and
    the watcher drops everything unspoken — text held in the tank, lines queued for TTS, finished WAVs waiting to
    play — and cuts off the line playing right now (same clear as Latest Subtitle, log `[reset] old text cleared
    (queued N, speaking M)`); a frame still being OCR'd when READ is switched off is never queued. Turning READ on
    again reads the subtitle currently on screen fresh (the repeat memory was cleared). The pill syncs
    automatically when READ is changed from the web popup, `R` key, Tk or the API.
  - **click RECT** → show/hide the rectangle overlay (green = shown, grey = hidden; log `[rect] rectangle shown` /
    `[rect] rectangle hidden`). Hidden means fully invisible and **click-through** (`setIgnoresMouseEvents_`), so it
    never blocks clicks on the video while you move around; reading keeps working either way. The state is saved in
    `toggle.json` (`"rect"`) and restored on the next start.
  - **click Latest Subtitle** → clear old / misread text and start fresh (log `[reset] old text cleared (queued N,
    speaking M)`). It drops everything unspoken — lines waiting in the tank, finished WAVs waiting to play — cuts
    off the line that is speaking right now, and forgets the repeat memory, so the next subtitle that appears is
    read normally (even if the same text was spoken before). Use it after switching windows made OCR read the wrong
    text. The panels clear HEARD / TRANSLATED / NOW READING / tank on the same `[reset]` line, and the watcher
    switches back from idle (2 s) OCR to the normal rate immediately.
  - **drag** → move the container (the cursor turns into a hand; needs more than 3 px of movement, so a shaky click
    still toggles) — the position is saved to `toggle.json`. A saved position that is no longer on any screen falls
    back to the bottom-right of the frame's screen.
  - **Esc** stops the watcher (same as the frame).
- Web panel: the floating **READ** popup at the bottom-right (or press **`R`**) — same state as the on-screen
  button (use it from a phone). Above it sits the **Latest Subtitle** button (or press **`C`**). Tk panel: tick the
  **READ** Checkbutton (enabled only while the watcher runs) and press **Latest Subtitle**.
- API: `POST /api/read {"on": true|false}` · `POST /api/reset` (Latest Subtitle) · `POST /api/color/pick` (Get colour — the watcher's pill opens the eyedropper loupe) · `/api/state` field `"read"`
  (true = reading).
- Restarts caused by a settings change or a crash **keep the READ state** — ON resumes reading immediately,
  OFF stays paused.
- Gate protocol: the watcher's stdin accepts `read on` / `read off` lines; on EOF it keeps the last state.
  `--start-delay S` (default `0`) remains for direct CLI use — the panels no longer pass it.

### 5. Tk panel (`.venv/bin/python -u radio_gui.py --autostart`)

Same logic as the web panel: status pill, START/STOP, **READ** Checkbutton (tick it to read the rectangle),
speech speed, OCR rate, OCR ENGINE (Burmese / English), SUBTITLE STYLE (Line / Phrase — live switch), "Slow OCR when no subtitle (10s → 2s)" toggle, TEXT TANK,
TRANSLATED → BURMESE, FRAME info. It shares `radio.json`. Do not run it at the same time as an autostarted web
panel.

### 6. Terminal command — `mysub`

The project's `mysub` launcher is symlinked into `~/.local/bin` (already on PATH), so typing `mysub` from **any
directory** starts the web panel server:

```bash
ln -sf "$PWD/mysub" ~/.local/bin/mysub    # once (inside the project folder)
mysub                                     # start the server + open the browser (http://127.0.0.1:8765/)
```

| Command | What it does |
|---|---|
| `mysub` | Start the server (watcher autostart) and open the browser. If the server is already running, just opens the browser |
| `mysub --no-open` | Start without opening the browser |
| `mysub --port 8800` | Start on another port (any other `web_gui.py` flag such as `--host 0.0.0.0` is passed through) |
| `mysub stop` | Stop the server and its watcher child |
| `mysub status` | Show whether it is running, plus status, settings and region |
| `mysub setup` | One-click setup / first-run check — downloads the models (asks for a Hugging Face token for the gated VoxNexus-MT), builds the translator engine, checks Screen Recording and runs the self-test. Safe to re-run: it skips what is already there |
| `mysub check` | Read-only status report (alias `mysub doctor`) — nothing is downloaded or changed; exits 1 if something is missing |
| `mysub --help` | Usage |

- `mysub` runs in the foreground — **Ctrl+C** in that terminal (or closing the window) stops the server and the
  watcher. From another terminal use `mysub stop`.
- The symlink resolves to the real project path, so `mysub` works from any directory.

---

## ⚙ How it works

```
┌─ web_gui.py ──────────────────────────┐     ┌─ radio_gui.py (Tk) ──────┐
│  HTTP server + web/index.html          │     │  "Subtitle Radio"        │
│  http://127.0.0.1:8765/                │     │                          │
└──────────────┬─────────────────────────┘     └────────────┬────────────┘
               └─────────────────┬──────────────────────────┘
                                 ▼
                     panel_core.py  (radio.json · build_args · PanelState)
                                 │  subprocess:
                                 ▼
   .venv/bin/python -u watch.py --engine vision|burmese --speak --frame
                                 │
   ┌─────────────────────────────┼──────────────────────────────┐
   ▼                             ▼                              ▼
WatcherFrame               capture (mss)                    Speaker
(overlay, region.json)     → OCR → TextTank             (synth thread + play thread)
                                                        translate ONCE → TTS → play
```

1. **Capture** — `capture.py` (mss) grabs the `region.json` rectangle frame by frame (default 3 fps).
2. **OCR** — `ocr.py` (Apple Vision, English) or `ocr_burmese.py` (BurVision-Lite PP-OCRv6, Burmese).
3. **Text Tank** (`text_tank.py`) — cleans OCR text and applies duplicate/stability checks. A line is queued once
   it is stable for `stable` frames (2), or immediately when it ends a sentence with confident OCR; a line without
   punctuation is flushed when it leaves the screen.
4. **Translate at TTS** (`translator.py` + `Speaker._speech_text()`) — **the tank stores OCR text only**. Each
   time the Speaker takes a queued line, it translates it **once** with VoxNexus-MT-0.6B
   (`eng_Latn → mya_Mymr`) and hands the Burmese text to TTS.
   *Why not translate before the tank?* Machine translation output can vary slightly between runs, so OCR would
   treat it as new text and speak it repeatedly. Keeping the tank on OCR text and translating only on the way to
   TTS fixes that.
5. **TTS** (`tts_nara.py`) — Nara Mini v1 ONNX (`models/nara-mini-v1/onnx/shoon/`), voice `shoon`, speed 0.5–3.0,
   played with AVFoundation. Latin text goes through num2words; Burmese numbers through my_numbers.
6. **Panel protocol** — `watch.py` prints a line protocol on stdout (`watching:`, `[HH:MM:SS] OCR text`,
   `[my] Burmese`, `>> speak:`, `[tank] {json}`, `[gate] reading paused|on`, `[ocr] engine burmese|english`).
   `panel_core.PanelState.feed(line)` turns those into status / heard / translated / speak / tank / reading / ocr. Panels control READ by writing `read on`
   / `read off` to the watcher's stdin. The web page polls `/api/state` every 0.5 s.

---

## 🧠 AI models & engines

Models (and the built translator engine) are not committed because of their size and their own licenses —
`models/` and `vendor/` are in `.gitignore`. Fetch or build them as below.

> **One-click way:** `.venv/bin/python scripts/setup.py` (or `mysub setup`) runs every step of *Setup (one time)*
> below for you — downloads, the gated-model token prompt, the engine build, the Screen Recording check and the
> self-test. `mysub check` only reports what is present. The manual steps are kept for reference.

| Component | Folder | Source | License |
|---|---|---|---|
| **BurVision-Lite PP-OCRv6 v0.1** (Burmese OCR) | `models/burvision/` | HF [`htoomyattun/BurVision-Lite-PPOCRv6-v0.1`](https://huggingface.co/htoomyattun/BurVision-Lite-PPOCRv6-v0.1) | **CC-BY-NC-SA-4.0** (non-commercial) |
| **PaddleOCR** (ppocr code) | `models/PaddleOCR/` | [`PaddlePaddle/PaddleOCR`](https://github.com/PaddlePaddle/PaddleOCR) | Apache-2.0 |
| **Nara Mini v1** (TTS, `shoon`) | `models/nara-mini-v1/` | HF [`YeeNyunn/nara-mini-v1`](https://huggingface.co/YeeNyunn/nara-mini-v1) | Apache-2.0 (Kokoro + VoxCPM2 attribution) |
| **VoxNexus-MT-0.6B Q4_0** (EN→MY) | `models/voxnexus-mt/` | HF [`voxnexusai/VoxNexus-MT-0.6B-GGUF`](https://huggingface.co/voxnexusai/VoxNexus-MT-0.6B-GGUF) — **gated** | VoxNexus MT Community License 1.0 + Gemma Terms |
| **voxnexus-mt.cpp v0.1.3** (engine) | `vendor/voxnexus-mt/` | [`VoxNexusAI/voxnexus-mt.cpp`](https://github.com/VoxNexusAI/voxnexus-mt.cpp) | MIT |

### Setup (one time)

```bash
.venv/bin/pip install -U "huggingface_hub[cli]"     # the hf command
.venv/bin/hf auth login                              # VoxNexus repo is gated — accept its terms on HF first

# 1) BurVision OCR (Burmese)  → models/burvision/
.venv/bin/hf download htoomyattun/BurVision-Lite-PPOCRv6-v0.1 --local-dir models/burvision

# 2) PaddleOCR code → models/PaddleOCR/  (ocr_burmese.py imports it via sys.path)
git clone --depth 1 https://github.com/PaddlePaddle/PaddleOCR.git models/PaddleOCR

# 3) Nara Mini v1 TTS → models/nara-mini-v1/
.venv/bin/hf download YeeNyunn/nara-mini-v1 --local-dir models/nara-mini-v1

# 4) VoxNexus-MT GGUF (gated) → models/voxnexus-mt/
.venv/bin/hf download voxnexusai/VoxNexus-MT-0.6B-GGUF VoxNexus-MT-0.6B-Q4_0.gguf --local-dir models/voxnexus-mt
#   also copy LICENSE · NOTICE · GEMMA_TERMS · SHA256SUMS from the HF repo into that folder

# 5) voxnexus-mt.cpp v0.1.3 engine → vendor/voxnexus-mt/bin + lib
brew install cmake ninja
git clone https://github.com/VoxNexusAI/voxnexus-mt.cpp.git vendor/voxnexus-mt.cpp
cd vendor/voxnexus-mt.cpp && git checkout v0.1.3
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF -DLLAMA_CURL=OFF
cmake --build build --target voxnexus-mt-cli
mkdir -p ../voxnexus-mt/bin ../voxnexus-mt/lib
cp build/bin/voxnexus-mt-cli ../voxnexus-mt/bin/
cp build/bin/libvoxnexus-mt*.dylib build/bin/libllama*.dylib build/bin/libggml*.dylib ../voxnexus-mt/lib/
install_name_tool -add_rpath @loader_path/../lib ../voxnexus-mt/bin/voxnexus-mt-cli
cd ../..   # vendor/voxnexus-mt.cpp (source + build) can be deleted; only bin + lib are needed
```

> **Important:** VoxNexus-MT is based on T5Gemma 2 — **upstream llama.cpp / Ollama / LM Studio cannot load the
> GGUF**. The `voxnexus-mt.cpp` engine is required.
> If the translator is missing, the watcher prints `translate: OFF (…)` and reads English text with an English
> voice; everything else keeps working.

### Where the files must live

```
models/
├── burvision/        v6small_w1280.yml · best_accuracy.pdparams · my_dict_v1_268.txt · config.json
├── PaddleOCR/        ppocr/ (PaddleOCR source — imported via sys.path)
├── nara-mini-v1/     synthesize.py · frontend/ · onnx/shoon/{encoder.onnx, decoder.onnx, voice.json}
└── voxnexus-mt/      VoxNexus-MT-0.6B-Q4_0.gguf (362,850,848 bytes) · LICENSE · NOTICE · GEMMA_TERMS
vendor/
└── voxnexus-mt/      bin/voxnexus-mt-cli · lib/libvoxnexus-mt*.dylib, libllama*.dylib, libggml*.dylib
```

---

## 🗂 Project structure

| File | Responsibility |
|---|---|
| `launcher.py` | macOS app entry point — single-instance lock, `WebPanel` + free port, Dock app window (`NSWindow` + `WKWebView`) loading the local panel, About/Reload menus, `--browser` fallback, `/api/quit` callback |
| `paths.py` | Path resolution — dev checkout vs bundled `RMSV.app` (`RMSV_BUNDLED=1`), `data_dir()` (`~/Library/Application Support/RMSV` when bundled), `models_dir()`, `vendor_dir()`, `web_dir()`, `log_dir()` |
| `backends/` | Platform adapters (`overlay_*`, `ocr_english_*`, `audio_*`, `permissions_*`, `process.py`) + `platform_name()` / `available(kind)`; macOS implemented, Windows stubs, Linux not yet — see [`docs/PLATFORMS.md`](docs/PLATFORMS.md) |
| `web_gui.py` | Web panel server (stdlib `ThreadingHTTPServer`, JSON API, watcher process controller, crash auto-restart, log) |
| `web/index.html` | Single-file production UI (embedded CSS/JS, no CDN) |
| `panel_core.py` | Logic shared by both panels — `DEFAULTS`, `READ_PAUSED_STATUS`, `load_settings`/`save_settings`, `build_args`, `PanelState` |
| `radio_gui.py` | Tk panel "Subtitle Radio" (dark, resizable, fitted to screen, always on top) + READ Checkbutton + Latest Subtitle button + SUBTITLE COLOUR (Auto/White/Yellow + Pick…) |
| `watch.py` | Watcher CLI — capture → OCR → tank → Speaker (synth + play threads), stdout protocol, `--start-paused`, stdin `read on`/`read off`/`reset`/`style X`/`color X`/`pick`, `ResetControl` (Latest Subtitle: clears tank + speaker, cuts off playback), `StyleControl` (subtitle style live), `ColourControl` (subtitle colour live + eyedropper request) |
| `spoken_style.py` | Spoken-style Burmese for TTS — `သည်။` → `ပါတယ်။` / `တယ်။` (random 50/50), `ပါသည်။` → `ပါတယ်။`; all listening-style rules live here |
| `watcher_frame.py` | Overlay frame + **floating READ container** (AppKit/NSWindow, all Spaces, drag-inside-to-move, resize handles, hover fade, six-row pill: COLOUR row (left = Auto → White → Yellow preset cycle, GET = NSColorSampler eyedropper loupe), STYLE switch = Line \| Phrase, OCR switch = မြန်မာ \| English, READ click = read/pause, RECT switch = show/hide the rectangle, Latest Subtitle = clear old / misread text, drag = move) |
| `capture.py` | Screen capture (`mss`), `region.json` + `toggle.json` load/save (button position + RECT switch state), region selection helper |
| `region_picker.py` | One-shot rectangle picker overlay (`watch.py --select` / `capture.py --select`) |
| `ocr.py` | English OCR — Apple Vision framework (pyobjc) |
| `ocr_burmese.py` | Burmese + English OCR — BurVision-Lite PP-OCRv6 (PaddleOCR) |
| `text_tank.py` | Text Tank — clean, dedupe, stability, queue cap, English punctuation rules, trusted lines, `clear()` + epoch for Latest Subtitle, subtitle styles `line` / `stream` + live `set_style()` (one tank, queue + repeat memory kept) |
| `translator.py` | VoxNexus-MT persistent CLI client (`eng_Latn` → `mya_Mymr`), 30 s timeout, restart retry |
| `tts_nara.py` | Nara Mini v1 ONNX TTS (`shoon`), English/Burmese g2p, number verbalization, stoppable playback (`stop_event`) |
| `demo.py` | Offline check: `tests/fixtures/subtitle_sample.png` → BurVision OCR → Nara TTS → `demo_speech.wav` |
| `scripts/setup.py` | One-click setup / first-run check (`--check`, `--verify`): Hugging Face downloads (token prompt for the gated model), engine build, Screen Recording check, self-test |
| `scripts/build_app.py` | Builds `dist/RMSV.app` (relocatable CPython + pruned site-packages + models + engine + licences, ad-hoc codesigned) and `dist/RMSV-<version>.dmg`; rebuilds stage into a fresh folder and move the old build to `build/old-<stamp>/` |
| `scripts/collect_licenses.py` | Regenerates `LICENSES/python-packages/` from the installed venv (licence files + `THIRD-PARTY.md`) |
| `assets/` | App icon (`icon_1024.png`, `icon_256.png`, `icon_128.png`) — used by the `.icns`, web favicon, About dialog |
| `LICENSES/` | Third-party licences shipped in the bundle/dmg: models (`models/`), Python, espeak-ng, and all bundled Python packages |
| `docs/` | `index.html` landing page (bilingual, GitHub Pages → https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/), `shot-preview.jpg` project preview, `shot-panel.jpg` App UI, `shot-real*.jpg` real-usage screenshots (YouTube English, Telegram မြန်မာ, word-by-word auto-captions, creator captions) + `shot-panel/guide/about.jpg` app screenshots, `PLATFORMS.md` (cross-platform design + Windows porting checklist), `icon.png` |
| `tests/` | 375 stdlib unittest cases (no models — fake watcher/CLI/NSEvent/setup) |
| `requirements.txt` | Python dependencies (Python 3.13 on macOS Apple Silicon) |
| `LICENSE` | MIT license — covers the project code only (models keep their own licenses) |
| `CONTRIBUTING.md` · `CODE_OF_CONDUCT.md` · `SECURITY.md` | How to contribute · Contributor Covenant 2.1 · how to report a vulnerability privately |
| `.github/` | Issue templates (bug / feature), PR template, and a manual `tests` workflow (`workflow_dispatch`, macOS, Python 3.13) |
| `Start Subtitle Radio Web.command` | Finder double-click launcher (web panel + autostart) |
| `mysub` | Terminal launcher — `mysub` (start) · `mysub stop` · `mysub status` · `mysub setup` · `mysub check` · `mysub --help` (symlink into `~/.local/bin`) |
| `radio.json` · `region.json` · `toggle.json` | Run-time state — auto-created, gitignored |

---

## 🔧 Configuration

### `radio.json` (settings — saved by the panels)

| Key | Default | Range | Meaning |
|---|---|---|---|
| `speed` | `1.4` | 0.5 – 3.0 | TTS speaking speed |
| `fps` | `3` | 1 – 10 | OCR rate (reads per second) |
| `idle` | `true` | bool | Slow OCR to every 2 s after 10 s without subtitles |
| `ocr` | `"burmese"` | `"burmese"` \| `"english"` | OCR engine |
| `translate` | `true` | always `true` | READ AS is fixed to Burmese — `false` is ignored |
| `style` | `"line"` | `"line"` \| `"stream"` | Subtitle style (switchable live; a stale `"auto"` falls back to Line) |
| `subtitle_color` | `"auto"` | `"auto"` \| `"white"` \| `"yellow"` \| `"#rrggbb"` | Text colour Burmese OCR looks for (switchable live; the eyedropper saves `#rrggbb`) |

### `region.json` (frame rectangle)

```json
{"region": [162, 602, 967, 153], "updated": "2026-12-24T14:28:06"}
```

`[x, y, w, h]` in screen pixels (Quartz top-left). Saved automatically whenever the frame is moved or resized.

### `toggle.json` (floating READ container: position + RECT switch)

```json
{"pos": [1318, -250], "rect": true, "updated": "2026-12-24T18:37:28"}
```

`[x, y]` — top-left corner of the floating container in screen pixels (Quartz top-left); saved whenever it is
dragged. `"rect"` — the RECT switch state (`true` = rectangle shown, `false` = hidden/click-through); missing means
shown. If the file is missing, or the saved position is no longer on any screen, the container appears at the
bottom-right of the frame's screen (24 px margin).

---

## 🔌 Web API

Default base: `http://127.0.0.1:8765` · POST bodies are JSON (`Content-Type: application/json`) · a POST whose
`Origin` does not match `Host` gets **403** (so another website cannot drive the watcher).

| Method | Path | What it does |
|---|---|---|
| `GET` | `/` | Web panel page |
| `GET` | `/api/state` | `{running, read, style, colour, status, tone, heard, translated, speak, hint, tank, settings, log, log_rev, region, uptime, server_time}` |
| `POST` | `/api/start` | Start the watcher — frame appears at once, READ OFF (paused) |
| `POST` | `/api/stop` | Stop the watcher (clears the transcript) |
| `POST` | `/api/toggle` | Stop if running, otherwise start (READ OFF) |
| `POST` | `/api/read` | `{"on": true\|false}` — READ on/off (409 if the watcher is not running, 400 if not a bool) |
| `POST` | `/api/settings` | Patch `{speed?, fps?, idle?, ocr?, style?, subtitle_color?, translate?}` — save + synchronous restart if running (READ state kept); `style` and `subtitle_color` (`auto` \| `white` \| `yellow` \| `#rrggbb`) are **live** (stdin `style X` / `color X`), no restart |
| `POST` | `/api/color/pick` | Get colour — opens the eyedropper loupe from the watcher's pill (409 if the watcher is not running); the picked colour comes back as `[color] subtitle colour #rrggbb` and is saved in `radio.json` |

```bash
curl -s http://127.0.0.1:8765/api/state | python3 -m json.tool
curl -s -X POST http://127.0.0.1:8765/api/start
curl -s -X POST -H 'Content-Type: application/json' -d '{"on":true}' http://127.0.0.1:8765/api/read
curl -s -X POST -H 'Content-Type: application/json' -d '{"ocr":"english","fps":4}' http://127.0.0.1:8765/api/settings
curl -s -X POST http://127.0.0.1:8765/api/stop
```

- Invalid values → **400** `{"error": "…"}` (e.g. `speed` outside 0.5–3.0, unknown `ocr`).
- `{"translate": false}` → **400** `{"error": "read-as is fixed to Burmese"}`; `{"translate": true}` is accepted
  as a no-op.
- If port 8765 is busy the server tries 8765–8784 automatically.

---

## ⌨ CLI reference

### `web_gui.py`

| Flag | Default | Meaning |
|---|---|---|
| `--autostart` | off | Start the watcher together with the server |
| `--no-open` | off | Do not open the browser |
| `--port N` | `8765` | Port |
| `--host H` | `127.0.0.1` | `0.0.0.0` = reachable from phone / LAN |

### `radio_gui.py`

| Flag | Meaning |
|---|---|
| `--autostart` | Start the watcher once the panel opens |

### `watch.py` (spawned by the panels; can also be run directly)

| Flag | Default | Meaning |
|---|---|---|
| `--engine vision\|burmese` | `vision` | OCR engine |
| `--lang en-US` | – | Vision recognition language |
| `--translate` | off | English OCR → Burmese (VoxNexus-MT) — requires `--speak` |
| `--speak` | off | Speak with Nara Mini v1 |
| `--frame` | off | Show the overlay frame (drag/resize; saves `region.json`) |
| `--region X,Y,W,H` | – | Set the rectangle explicitly |
| `--select` | off | Pick the rectangle at startup |
| `--display N` | auto | Monitor for the frame (auto = display under the mouse) |
| `--interval S` | `1.0` | Seconds between OCR runs (`1/fps`) |
| `--speed X` | `1.3` | TTS speed |
| `--style line\|stream` | `line` | Subtitle style: **line** = full-line subtitles (frame = one subtitle) · **stream** = Phrase mode (rolling captions collected into sentences and cut at `. ! ? …` · `။ ၊`). Can be switched live with stdin `style X` or the pill |
| `--subtitle-color auto\|white\|yellow\|#rrggbb` | `auto` | Text colour Burmese OCR looks for: **auto** = white + yellow/gold · **white** · **yellow** · **#rrggbb** (picked with the eyedropper). Can be switched live with stdin `color X` / `pick` or the pill's COLOUR row |
| `--stable N` | `2` | Frames a line must be stable before queueing |
| `--idle-after S` / `--idle-interval S` | `10` / `2` | Idle mode (0 = off) |
| `--start-paused` | off | Show the frame but stay paused — OCR starts when stdin receives `read on` (used by the panels) |
| `--start-delay S` | `0` | Seconds before the first OCR read (legacy — the panels no longer use it) |
| `--count N` | `0` | Stop after N frames (0 = until stopped) |

Others: `capture.py --select` / `capture.py --region X,Y,W,H` (choose/set the rectangle) ·
`demo.py [--image path] [--no-speak]` (offline OCR → TTS check) ·
`scripts/setup.py [--check | --verify | --skip-verify] [--engine-tag TAG]` (one-click setup / first-run check).

---

## 🔧 Build the macOS app

```bash
# models + engine must be set up first (mysub setup / scripts/setup.py)
.venv/bin/python scripts/build_app.py              # → dist/RMSV.app + dist/RMSV-1.0.0.dmg
.venv/bin/python scripts/build_app.py --app-only   # app only (no dmg)
.venv/bin/python scripts/build_app.py --no-sign    # skip the ad-hoc codesign step
```

- **Inside the bundle:** `Contents/Resources/{app,python,models,vendor,licenses}` — relocatable CPython 3.13
  (`--base-python`, default = the venv's base Python, `sys.base_prefix`; override with `RMSV_BASE_PYTHON`), pruned site-packages from
  `.venv`, the 4 models (PaddleOCR docs/tests pruned), `voxnexus-mt-cli`, licences, `icon.icns`.
- **Size:** app ~1.4 GB (models 593 MB + python ~780 MB) → dmg ~0.5–0.7 GB. A build takes ~5–8 minutes (codesign + dmg compression).
- **Codesign:** ad-hoc (`codesign --force --deep --sign -`) + `--verify --deep --strict`. There is no Apple Developer ID, so the
  app is not notarized — on first launch use Open Anyway / right-click → Open (see the app section above).
- **Rebuild:** builds into a fresh staging folder and swaps it into `dist/` only on success; the previous build is renamed into
  `build/old-<stamp>/` (never auto-deleted — remove `build/` yourself when you no longer need it).
- **Regenerate licences:** `.venv/bin/python scripts/collect_licenses.py` (after adding a package)
- **Try the app:** `open dist/RMSV.app` — its data lives in `~/Library/Application Support/RMSV/` (separate from the dev
  checkout); log: `/tmp/frame.log`.

---

## 🧪 Tests

```bash
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
# → Ran 375 tests ... OK   (no models needed, ~5 s)
```

- `test_setup.py` — first-run status detection (models, engine, build tools, Screen Recording allowed/denied/unknown), `--check` exit codes, Hugging Face download calls + gated error message + token sources, cmake configure command, engine output copy (symlinks + executable bit), rpath idempotence, cmake/ninja wheel fallback, GGUF checksum, full setup downloads only what is missing
- `test_text_tank.py` — tank flushing, duplicates, queue cap, English punctuation rules, trusted lines, `clear()` drops queue + held tail + repeat memory and bumps the epoch
- `test_text_tank_styles.py` — subtitle styles: `line`/`stream` switch (default Line, `auto` falls back to Line, queue + memory kept, pending dropped, `clear()` resets stream), **line** (whole frame = one block, 2 frames or sentence end, replaced/blank flush, low-score flash dropped, **screen memory**: static caption read once over 30 s, OCR-jitter variant not re-read, single blank glitch keeps it, 2 blank frames re-read, flushed block remembered, `clear()` / style switch forget it, new block replaces it), **stream** (sentence collected until punctuation, several sentences in one window, scrolling accumulation, paused caption not repeated, blank flush, unrelated caption flushes pending first, stall timeout, growing phrase resets stall, max-wait cap, long-phrase cut, OCR misread corrected, switching to stream mid-sentence does not repeat)
- `test_watcher_frame.py` — frame drag-inside / handle resize / hover fade logic, RECT switch hiding forces alpha 0 + ignores hover/clicks, showing brings it back bright; floating READ container (6 rows, 116×158): top COLOUR row (left click = Auto → White → Yellow cycle, right GET = eyedropper callback, drag does not trigger, colour sync, `next_colour`, `_nscolor_to_hex`, pill `[color]` log + pick request → NSColorSampler (mock) + cancel), STYLE row (Line / Phrase — halves click, callback, drag does not trigger, active segment green), OCR row (left မြန်မာ / right English click picks the engine, callback, drag does not trigger, active segment green + label colours), READ click toggles (never on drag), RECT click toggles only the rectangle, Latest Subtitle click calls its callback only, drag from any row moves without triggering, small jitter stays a click, gate + style sync, Esc stops, ON/OFF + RECT + Latest Subtitle colours, knob/LED positions, bin icon, five dividers, two colour dots + GET button, saved/default position, RECT state restored and persisted alongside the position, `toggle.json` round-trip (fake NSEvent/NSCursor/NSColor/NSBezierPath)
- `test_gui_parse.py` — panel stdout parsing, `build_args` (`--start-paused`, `--style`, `--subtitle-color`), `[gate]` lines → READ state, `[ocr]` line → `_set_ocr`, `[style]` line → `_set_style` (live stdin, no restart), `[color]` line → `_set_colour` (live stdin `color X`, `pick`, no restart), `[my]` translated line, `[reset]` clears the transcript
- `test_tts_english.py` — English number verbalization
- `test_translator.py` — subprocess protocol, crash retry, timeout, missing files (fake CLI)
- `test_speaker.py` — tank keeps English, translate once per line, volatile output causes no repeats, fallback, disable after 3 failures, spoken style applied before TTS, `_stdin_control` gate (`read off`/`read on`/`reset`/`style X`, last command wins, EOF keeps state), `StyleControl` (live tank switch, pending before attach, quiet pill switch), `ColourControl` (presets + `#rrggbb` normalise, unknown ignored, announce once, quiet switch, stdin `color X` / `pick`), `_set_read` shared with the on-screen button, `_grace_wait`, `Speaker.clear()` stops the playing line + drops waiting WAVs, a line being synthesized when cleared is never spoken, `ResetControl` pending-before-ready + wake, new lines still work after a clear, READ gate (closed gate blocks synthesis, READ off silences queued + playing lines, `_set_read` on_pause fires only on the on→off change, stdin `read off` clears old text)
- `test_spoken_style.py` — `သည်။` → random `ပါတယ်။` / `တယ်။`, `ပါသည်။` never doubled, multi-sentence lines, other endings untouched
- `test_ocr_colour.py` — subtitle colour masks: `normalize_colour`/`is_colour` (auto · white · yellow · `#rgb`/`#rrggbb`, unknown → auto), synthetic white/yellow frames (auto reads both, white/yellow restrict, picked `#ffe600` vs `#ffffff` hue match), dark text on a white page, real fixtures (white 2 lines, pale-yellow `subtitle_yellow_sample.jpg` 1 line — white mode misses it, auto/yellow/picked find it)
- `test_paths.py` — dev vs bundled resolution, env overrides (`RMSV_DATA_DIR`, `RMSV_RESOURCE_ROOT`, `RMSV_LOG_DIR`), `app_data_dir` for darwin/win/linux, `data_file`/`settings_path`/`region_path`/`toggle_path`, `ensure_data_dir`
- `test_backends.py` — `platform_name`, `available()`, `BackendUnavailable`, macOS adapters (overlay/ocr/audio/permissions), `parent_gone`, Windows stubs, unknown platform
- `test_launcher.py` — single-instance lock, `instance.url`, port probing + fallback, `shutdown()` idempotence, `/api/quit` callback, headless subprocess single-instance + SIGTERM exit
- `test_build_app.py` — `Info.plist` keys, launcher shell script, `icon.icns` sizes, site-packages/base-python/PaddleOCR pruning, model + vendor copies, app file copy, READ ME FIRST text, `remove_tree`, size/hash helpers
- `test_web_gui.py` — controller lifecycle with a fake watcher, settings validation/persistence, sync restart, concurrent toggles (no orphan), READ toggle (start paused, `/api/read` on/off, restarts keep READ state), `/api/reset` (409 when stopped, clears the transcript when running), floating container OCR line → save + restart with the other engine (READ state kept, no restart loop), subtitle style saved + passed as `--style`, live switch without restart (`/api/settings {"style": …}`, pill `[style]` line saves without restart), style line in `PanelState`, subtitle colour saved + passed as `--subtitle-color`, live switch without restart (`/api/settings {"subtitle_color": …}`, pill `[color]` line saves without restart), `/api/color/pick` (409 when stopped, picked `#rrggbb` saved live), `[color]` line in `PanelState`, colour control markers in the page, HTTP API 200/400/403/404/409, READ AS fixed, `[gate]`/`[ocr]` status lines, `PanelState` resets, top-bar tip button between Guide and Start listening (gold `btn-tea`, inline SVG cup/leaf icon with `stroke="currentColor"`, no emoji, external support link, support URL synced)

---

## 🩺 Troubleshooting

| Symptom | What to check / fix |
|---|---|
| Frame not visible / cannot move | Click inside the rectangle (the cursor turns into a hand) and drag; drag a handle to resize. If it is completely invisible and clicks pass through, the **RECT** switch at the bottom of the floating READ container is off — click it to show the rectangle again (green = shown). The frame can be dragged to any display. |
| Rectangle blocks clicks on the video | Click the **RECT** switch on the floating READ container to hide the rectangle (grey = hidden) — it becomes invisible and click-through; reading (READ) keeps working. |
| Start pressed but nothing is read | Start launches the watcher as `PAUSED — READ is off` — click the floating **READ** button on screen (bottom-right of the frame's screen, amber = paused, green = reading), or the web READ popup / `R` key. Check the log for `[gate] reading on`. |
| READ button not visible / cannot move | It is a floating pill like the frame — drag it (the cursor becomes a hand) to any monitor; its position is saved in `toggle.json`. If the saved position is off-screen it returns to the bottom-right of the frame's screen. |
| Want to switch the OCR engine quickly | Click the **မြန်မာ \| English** row at the top of the floating container (or use OCR ENGINE in the panel) — the setting is saved and the watcher restarts with the other engine (READ state kept). |
| Yellow / gold subtitles are skipped (Burmese OCR) | Set **Subtitle colour** to **Yellow** (or **Auto**) in the panel / the pill's **COLOUR** row, or click **GET** and pick the subtitle text on screen with the eyedropper (log `[color] subtitle colour …`). Apple Vision (English) reads yellow already. |
| Wrong / old text was read while switching windows | Click **Latest Subtitle** at the bottom of the floating container (or the web/Tk Latest Subtitle button, or press `C`) — it drops queued lines, cuts off the line still speaking and clears the repeat memory, so the next subtitle is read fresh (log `[reset] old text cleared`). |
| OCR is reading the panel's own text | The frame is over the web page/panel — move it over the video subtitle area. |
| Nothing is read / screen not captured | System Settings → Privacy & Security → **Screen Recording**: allow Terminal/IDE, then restart the app. |
| `translate: OFF (…)` | `vendor/voxnexus-mt/bin/voxnexus-mt-cli` or `models/voxnexus-mt/VoxNexus-MT-0.6B-Q4_0.gguf` is missing/broken — follow "AI models & engines". |
| Burmese OCR error / model missing | Check `models/burvision/` and `models/PaddleOCR/`; or use OCR ENGINE = **English** for now. |
| No sound | Look for `tts error:` / `audio error:` in the log; check the output device; check `models/nara-mini-v1/onnx/shoon/`. |
| `WATCHER EXITED — restarting (n/3)…` | The watcher crashed — inspect `/tmp/frame.log` and the panel log. After 3 quick crashes it stays `STOPPED`. |
| Port 8765 busy | The panel tries 8765–8784 automatically, or pass `--port 8800`. |
| Web panel does not open | Open the URL printed in the terminal yourself; check the server with `curl -s http://127.0.0.1:8765/api/state`. |
| Tk panel not showing | Restart the panel (`pkill -f radio_gui.py`, run again). |

Log files: `/tmp/frame.log` (watcher), `/tmp/web_gui.log` (web server), `/tmp/radio.log` (Tk panel).

---

## 🔒 Privacy & security

- **Everything is local** — capture, OCR, translation and TTS all run on your Mac. Nothing is sent anywhere at
  runtime.
- The web panel binds to `127.0.0.1` by default (reachable only from your Mac).
- With `--host 0.0.0.0` any device on your LAN can open the panel — there is **no login**. Use it only on a
  trusted Wi-Fi.
- POST requests must have `Origin` == `Host` (else 403) to block CSRF from other websites.
- Found a security problem? Please report it privately — see [SECURITY.md](SECURITY.md) (do not open a public
  issue).

---

## 🗺 Limitations & roadmap

**Current limitations**

- Tested on macOS Apple Silicon only (the Windows/Linux foundation is in place — `backends/`, `docs/PLATFORMS.md` checklist).
- English OCR text is always spoken **in Burmese** — READ AS is fixed to Burmese and has no GUI control.
- You pick the OCR engine manually; there is no auto-detection (deliberately not added).
- Only the `shoon` voice is exposed (Nara Mini v1 ships four voices; the UI does not offer a choice yet).
- BurVision-Lite is **CC-BY-NC-SA-4.0 (non-commercial)**; VoxNexus-MT uses a community license — commercial use
  must follow those terms (see License below).
- No subtitle history/export, auto-update (Sparkle) or Apple notarization (needs a Developer ID) yet.

**Possible next steps**

- [x] Align the UI/launcher branding with the project name RMSV (panel brand, About dialog, icon, onboarding)
- [ ] Voice picker (Nara Mini v1 has 4 voices) / speed presets
- [ ] More languages / translation directions
- [ ] Save/export transcripts (SRT/TXT)
- [x] `.app` + `.dmg` packaging (`scripts/build_app.py`), WKWebView app window, bundled licences
- [ ] Windows build (`docs/PLATFORMS.md` checklist) / launchd auto-start
- [ ] Screenshots / GIFs in the README

---

## 🤝 Contributing

- Issues and PRs are welcome — in English or Burmese. The short guide is [CONTRIBUTING.md](CONTRIBUTING.md);
  everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
- Before sending a change, run `-W error::ResourceWarning -m unittest discover -s tests`. A manual GitHub Actions
  workflow (`.github/workflows/tests.yml`, run from the Actions tab) runs the same command on macOS if you want it.
- **Design decisions to keep** (do not change unless fixing a bug):
  - Translation must stay **after** the Text Tank (right before TTS) — translating before the tank causes
    repeated speech.
  - Do not re-add a READ AS control or `--engine auto`.
  - Start must launch the watcher with **READ OFF** (frame + floating READ container up at once, no OCR) — reading
    starts only after the on-screen READ row (or web popup / R key / `/api/read`) switches it on. Do not
    re-add the 10-second countdown.
  - The floating container keeps its top **COLOUR row**: left click cycles Auto → White → Yellow (`[color] subtitle colour X`),
    right **GET** opens the macOS eyedropper (`NSColorSampler`) and stores the picked `#rrggbb`; both switch live
    without restarting the watcher or touching READ.
  - The floating container keeps its **OCR row (မြန်မာ | English)**: a click prints `[ocr] engine english` /
    `[ocr] engine burmese`, and the panel saves the setting and restarts the watcher with the other engine (READ
    state kept).
  - The floating container keeps its **RECT** row (show/hide the rectangle overlay). Hidden must set alpha 0, skip
    the interior fill and ignore mouse events (`setIgnoresMouseEvents_`) so clicks pass through.
  - The floating container keeps its bottom **Latest Subtitle** row (clear old / misread text): it clears the tank
    (queue, pending tail, repeat memory, transcript) and the speaker (waiting WAVs + stops the current playback via
    the tank epoch + `stop_event`), logs one `[reset]` line, and resets idle timing in `run_loop`. It must not
    change the READ gate or the rectangle visibility.
  - The overlay frame interior must keep the 6/255 tint — it is what lets the rectangle accept the mouse for
    drag-to-move. Skip the fill while hidden (alpha 0) so clicks pass through to the video.

---

## ☕ Support (buy me a coffee)

RMSV is **free and complete**. If it helps you, you can buy me a coffee — purely voluntary —
👉 **[https://donate-win.netlify.app/](https://donate-win.netlify.app/)** (KBZPay · Aya Pay · WavePay · MMQR)

- **Optional tip only** — nothing is unlocked, there are no ads, and the app stays complete whether you donate or not.
- **Licence:** a donation does **not** grant a commercial licence to the bundled AI models (BurVision CC BY-NC-SA 4.0 ·
  VoxNexus-MT Community License · Nara Apache-2.0); commercial use needs permission from the respective model authors.
- In the app: **About → ☕ Buy me a coffee** and the footer's **☕ Support** link (opens in your default browser).
- **Developer — Ko Win Htike:** [GitHub](https://github.com/kowinhtike) · [TikTok](https://www.tiktok.com/@itbywinhtikeofficial) · [YouTube](https://www.youtube.com/@itbywinhtikeofficial) · [Facebook](https://www.facebook.com/share/19mqnRka3D/) · [Telegram](https://t.me/winailab)

---

## 📜 License & credits

### Project code

**MIT** — see [LICENSE](LICENSE). Copyright © 2026 **Ko Win Htike** (kowinhtike). You may use, modify and redistribute the
code freely, provided the copyright notice and permission notice are kept.

> **Scope.** The MIT license covers this repository's code (the Python files, `web/index.html`, the launchers, the
> tests and the docs). It does **not** relicense the AI models or the translator engine: they are downloaded or
> built separately and stay under their own licenses below. In particular **BurVision-Lite is CC-BY-NC-SA-4.0
> (non-commercial)**, so a copy of RMSV that runs with the Burmese OCR model is for non-commercial use; and
> products using VoxNexus-MT must display **"Powered by VoxNexus"**.

**Licences shipped in the bundle:** app and dmg include [`LICENSES/`](LICENSES/README.md)
(`RMSV.app/Contents/Resources/licenses/`) — models (`LICENSES/models/`), Python, the espeak-ng notice, and the licence
files of all 73 bundled Python packages (`LICENSES/python-packages/` + `THIRD-PARTY.md`). The app's **About** dialog
summarises them as well.

### Third-party models & engines (separate licenses)

| Component | License | Key terms |
|---|---|---|
| **BurVision-Lite PP-OCRv6 v0.1** (htoomyattun) | CC-BY-NC-SA-4.0 | **Non-commercial only**; derivatives must stay under CC-BY-NC-SA-4.0 |
| **VoxNexus-MT-0.6B** (CYBERNEXUS) | VoxNexus MT Community License 1.0 + Gemma Terms of Use | Free for personal/eval/non-commercial; commercial use by organisations ≤ USD 1M revenue requires registration; products must display **"Powered by VoxNexus"**; larger organisations need an Enterprise License |
| **Nara Mini v1** (YeeNyunn) | Apache-2.0 | Redistribution requires attribution + notices (Kokoro — hexgrad; VoxCPM2 — OpenBMB; Nara contributors / naraaudio.app) |
| **PaddleOCR** | Apache-2.0 | Keep the license/NOTICE when using the code |
| **voxnexus-mt.cpp** (based on llama.cpp/ggml) | MIT | Keep the copyright notice |
| **Apple Vision framework** | macOS system framework | Under Apple's OS terms |

- This project is not affiliated with Apple, VoxNexus, Nara Audio, htoomyattun or PaddlePaddle.
- If you plan commercial use, review the model licenses above first (this is not legal advice).

### Credits

- **VoxNexus-MT** — [voxnexusai/VoxNexus-MT-0.6B-GGUF](https://huggingface.co/voxnexusai/VoxNexus-MT-0.6B-GGUF) · [voxnexus-mt.cpp](https://github.com/VoxNexusAI/voxnexus-mt.cpp)
- **Nara Mini v1** — [YeeNyunn/nara-mini-v1](https://huggingface.co/YeeNyunn/nara-mini-v1) · [naraaudio.app](https://naraaudio.app) (Kokoro · VoxCPM2)
- **BurVision-Lite** — [htoomyattun/BurVision-Lite-PPOCRv6-v0.1](https://huggingface.co/htoomyattun/BurVision-Lite-PPOCRv6-v0.1) · PaddleOCR
- Libraries: `mss`, `pyobjc`, `onnxruntime`, `paddlepaddle`, `numpy`, `num2words`, `phonemizer-fork`, `espeakng-loader`, `misaki`, `opencv-python-headless`, `pillow`, `pyclipper`, `shapely`, `scikit-image`, `pyyaml`
- Sibling project: [myanmar-live-translator](https://github.com/kowinhtike/myanmar-live-translator) — realtime English ⇄ Burmese speech translation

---

**Realtime Myanmar Subtitle Vision** · realtime screen subtitles read aloud in Burmese — macOS
