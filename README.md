# Realtime Myanmar Subtitle Vision

**မျက်နှာပြင်ပေါ်က စာတန်း (subtitle) တွေကို မြန်မာအသံနဲ့ အချိန်နဲ့တပြေးညီ ဖတ်ပေးတဲ့ macOS app**

![Tests: 375 passed](https://img.shields.io/badge/tests-375%20passed-brightgreen.svg)
![Platform: macOS Apple Silicon](https://img.shields.io/badge/platform-macOS%20Apple%20Silicon-black.svg)
![Python 3.13](https://img.shields.io/badge/Python-3.13-blue.svg)
![Local only](https://img.shields.io/badge/100%25-local%20%C2%B7%20no%20cloud-success.svg)
![UI: Web + Tk](https://img.shields.io/badge/UI-Web%20%2B%20Tk-orange.svg)
[![Website: live landing page](https://img.shields.io/badge/website-live%20landing%20page-00c878.svg)](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/)

**English:** [README.en.md](README.en.md)

**Realtime Myanmar Subtitle Vision** (အတိုကောက် **RMSV**) က movie, YouTube, Telegram, Zoom စတဲ့
ဘယ် app မဆိုရဲ့ မျက်နှာပြင်ပေါ်မှာပေါ်နေတဲ့ စာတန်းတွေကို rectangle တစ်ခုအတွင်း ဖမ်းယူပြီး —
OCR ဖတ် → Text Tank ထဲ သိမ်း → (English စာတန်းဆိုရင်) မြန်မာလို **တစ်ခါပဲ** ဘာသာပြန် → **မြန်မာအသံ** နဲ့
ဖတ်ပေးတဲ့ realtime system ပါ။ Control panel ကို **web browser** (http://127.0.0.1:8765/) ဒါမှမဟုတ်
**Tk panel** ("Subtitle Radio") ကနေ ထိန်းချုပ်နိုင်ပြီး အားလုံး သင့် Mac ပေါ်မှာပဲ run တယ် — account မလို၊ cloud မတင်။

![RMSV project preview — ဗီဒီယို subtitle ကို rectangle နဲ့ ဖမ်းပြီး မြန်မာအသံနဲ့ ဖတ်နေစဉ် — ညာဘက်အောက်မှာ floating pill](docs/shot-preview.jpg)

*Project preview — rectangle က subtitle ကို ဖမ်းပြီး RMSV က မြန်မာအသံနဲ့ ဖတ်နေစဉ် (ညာဘက်အောက်က pill: COLOUR/GET · Line/Phrase · မြန်မာ/English · READ · RECT · Latest Subtitle)။ App UI ပုံကို အောက်က [Web panel](#2-web-panel-http1270018765) မှာ ကြည့်ပါ။*

| ① YouTube · English subtitle | ② Telegram · Korea ဇာတ်လမ်း · မြန်မာ subtitle |
|---|---|
| ![RMSV ကို တကယ်သုံးနေစဉ် — YouTube video ရဲ့ English subtitle ကို English OCR နဲ့ ဖတ်ပြီး မြန်မာလို ဖတ်နေစဉ်](docs/shot-real.jpg) | ![RMSV ကို တကယ်သုံးနေစဉ် — Telegram က Korea ဇာတ်လမ်းရဲ့ မြန်မာ subtitle ကို မြန်မာ OCR (BurVision) နဲ့ ဖတ်နေစဉ်](docs/shot-real-my.jpg) |
| **English OCR** (Apple Vision) → VoxNexus-MT → မြန်မာအသံ | **မြန်မာ OCR** (BurVision) → မြန်မာအသံ (ဘာသာပြန်မလို) |
| **③ YouTube · စာတစ်လုံးချင်း ဝင်လာတဲ့ auto-caption (Elon Musk)** | **④ YouTube · Creator က စနစ်တကျ ထည့်ထားတဲ့ caption · မြန်မာ subtitle (WWDC24)** |
| ![RMSV ကို တကယ်သုံးနေစဉ် — Elon Musk ဗီဒီယိုရဲ့ စာတစ်လုံးချင်း ပေါ်လာတဲ့ YouTube auto-caption ကို English OCR နဲ့ ဖတ်နေစဉ်](docs/shot-real-words.jpg) | ![RMSV ကို တကယ်သုံးနေစဉ် — WWDC24 ဗီဒီယိုရဲ့ creator ထည့်ထားတဲ့ မြန်မာ caption ကို မြန်မာ OCR (BurVision) နဲ့ ဖတ်နေစဉ်](docs/shot-real-wwdc.jpg) |
| **English OCR** → VoxNexus-MT → မြန်မာအသံ | **မြန်မာ OCR** (BurVision) → မြန်မာအသံ (ဘာသာပြန်မလို) |

*တကယ့်အသုံးပြုမှု ၄ မျိုး — screen ပေါ်မှာ ပေါ်နေတဲ့ **မြန်မာ / English subtitle ဘယ်မျိုးမဆို** RMSV က မြန်မာအသံနဲ့ ဖတ်ပေးတယ်: ① YouTube ရဲ့ English subtitle · ② Telegram က Korea ဇာတ်လမ်းရဲ့ မြန်မာ subtitle · ③ စာတစ်လုံးချင်း ဝင်လာတဲ့ YouTube auto-caption (Elon Musk) · ④ Creator က စနစ်တကျ ထည့်ထားတဲ့ မြန်မာ caption (WWDC24)။ ပိုကြည့်ရန် → [Website (မြန်မာ/English)](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/)*

```
screen rectangle → OCR → Text Tank → translate at TTS → Burmese speech
  (overlay frame)   (2 engines)  (dedupe)  (VoxNexus-MT)   (Nara Mini v1 · shoon)
```

---

## 📦 macOS App (.dmg): non-dev သုံးသူများအတွက်

Python, model များ၊ translator engine အားလုံး app ထဲမှာ ပါပြီးသား — install လုပ်စရာ မလို၊ internet မလိုဘဲ အလုပ်လုပ်တယ်။

🌐 **Website (မြန်မာ/English — ပုံများ၊ အသုံးပြုနည်း၊ FAQ):** [**https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/**](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/)

1. [**GitHub Releases ကနေ `RMSV-1.0.0.dmg` ကို download လုပ်ပါ**](https://github.com/kowinhtike/realtime-myanmar-subtitle-vision/releases/latest)
2. `RMSV-1.0.0.dmg` ကို double-click ပါ → ပွင့်လာတဲ့ window ထဲက **RMSV.app** ကို **Applications** folder ထဲ drag ဆွဲထည့်ပါ။
3. Applications ထဲက **RMSV** ကို double-click ပါ။
4. "developer cannot be verified" ဆိုတဲ့ စာသား ပေါ်လာရင် (app ကို Apple notarize မလုပ်ထားဘဲ ad-hoc signed ပဲ ဖြစ်လို့ —
   ဒါက ပုံမှန်ပါ၊ virus မဟုတ်ပါ):
   - **macOS 15 (Sequoia) နဲ့ အထက်:** System Settings → **Privacy & Security** → အောက်ကို scroll → **Open Anyway** → စကားဝှက် ထည့် → **Open**
   - **macOS 12–14:** Applications ထဲက RMSV ကို **right-click (control-click) → Open → Open**
5. RMSV window (web panel ပါတဲ့ app window) ပွင့်လာမယ်။ Setup banner က **Allow Screen Recording** ကို နှိပ်ပါ →
   **System Settings → Privacy & Security → Screen Recording** မှာ **RMSV** ကို ON ပါ → panel ထဲက **Re-check** ကို နှိပ်ပါ
   (မဖြစ်ရင် RMSV ကို ပိတ်ပြီး ပြန်ဖွင့်ပါ)။
6. **START** ကို နှိပ်ပါ → screen ပေါ်မှာ rectangle + floating pill ပေါ်လာမယ် → pill ထဲက **READ** ကို နှိပ်မှ စာတန်း ဖတ်စမယ်။
   Pill ရဲ့ ထိပ်ဆုံးအတန်း **Line | Phrase** နဲ့ subtitle style၊ ဒုတိယအတန်း **မြန်မာ | English** နဲ့ OCR engine ရွေးနိုင်တယ်။
7. ပိတ်ချင်ရင် **Cmd+Q** (သို့) panel ရဲ့ ညာဘက်အပေါ် **Quit app** ခလုတ်။
   အသစ်စသူများအတွက် — ထိပ်က **Guide** ခလုတ် (About နဲ့ ကော်ဖီတိုက်ရန် ကြားက) ကို နှိပ်ရင် မြန်မာလို အဆင့် ၆ ဆင့် လမ်းညွှန် ပွင့်လာမယ် (ပထမဆုံးအကြိမ် ဖွင့်ချိန်မှာ အလိုလို ပွင့်ပြီး၊ ပိတ်လိုက်ရင် နောက်တစ်ခါ မဖွင့်တော့ပါ)။
   Guide နဲ့ Start listening ကြားက အဝါရောင် outline **ကော်ဖီတိုက်ရန်** ခလုတ် (ခွက်နဲ့ လက်ဖက်ရွက် icon) က စေတနာအလျောက် tip page ကို browser အသစ်မှာ ဖွင့်တယ်။

- Settings/data: `~/Library/Application Support/RMSV/` (`radio.json`, `region.json`, `toggle.json`) · log: `/tmp/frame.log`
- Licences: app ထဲက **About** ခလုတ် (သို့) dmg ထဲက `LICENSES/` folder (သို့) `RMSV.app/Contents/Resources/licenses/`
- ကြိုက်ရင် **☕ [ကော်ဖီတိုက်ရန်](https://donate-win.netlify.app/)** (KBZPay / Aya Pay / WavePay / MMQR) — ဒါမှမဟုတ် ထိပ်က အဝါရောင် **ကော်ဖီတိုက်ရန်** ခလုတ် — စေတနာအလျောက်သာပါ၊ feature ဘာမှ မဖွင့်ပေးဘူး။

---

## 🪟 Windows App (.zip): Windows 10/11 (64-bit)

Python, model များ၊ translator engine အားလုံး zip ထဲမှာ ပါပြီးသား — install လုပ်စရာ မလို၊ internet မလိုဘဲ အလုပ်လုပ်တယ်။

1. [**GitHub Releases ကနေ `RMSV-1.0.0-win64.zip` (~876 MB) ကို download လုပ်ပါ**](https://github.com/kowinhtike/realtime-myanmar-subtitle-vision/releases/download/v1.0.0/RMSV-1.0.0-win64.zip)
2. zip ကို ဖြည်ပြီး **`RMSV` folder တစ်ခုလုံး**ကို သင့်စက်ထဲ ကူးထည့်ပါ (ဥပမာ `C:\RMSV`)။ `RMSV.exe` ကို `app / python / models / vendor` folder များနဲ့ ခွဲပြီး မရွှေ့ပါနဲ့။
3. `RMSV.exe` ကို double-click ပါ။ Windows SmartScreen က **"Windows protected your PC"** ပြနိုင်တယ် (code-sign certificate မပါသေးလို့) → **More info** → **Run anyway**။
4. **Start listening** ကို နှိပ်ပါ → rectangle ပေါ်လာမယ် → subtitle ပေါ် ရွှေ့ပြီး floating pill က **READ** ကို နှိပ်ပါ။ **COLOUR/GET · Line | Phrase · မြန်မာ | English** ခလုတ်များက mac နဲ့ အတူတူပါပဲ (အသေးစိတ် → [Guide](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/#guide))။
5. ပိတ်ချင်ရင် panel ရဲ့ **Quit app** (သို့) window ကို ပိတ်ပါ။

- Settings/data: `%APPDATA%\RMSV\` · logs: `%TEMP%\frame.log`, `%TEMP%\web_gui.log`, `%TEMP%\RMSV-launcher.log`
- Licences: app ထဲက **About** ခလုတ် (သို့) zip ထဲက `licenses/` folder
- Developer: **Ko Win Htike** (kowinhtike)
- App ကို ကိုယ်တိုင် build လုပ်ချင်ရင် → [App ကို build လုပ်နည်း](#-app-ကို-build-လုပ်နည်း-build-the-macos-app) ·
  Landing page: [**https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/**](https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/) · Windows porting: [`docs/PLATFORMS.md`](docs/PLATFORMS.md)

---

## 📖 မာတိကာ

| အပိုင်း | ဘာကို ဖတ်ရမလဲ |
|---|---|
| [macOS App (.dmg)](#-macos-app-dmg-non-dev-သုံးသူများအတွက်) | download + install (developer မဟုတ်သူများအတွက်) |
| [Windows App (.zip)](#-windows-app-zip-windows-1011-64-bit) | download + install (Windows 10/11 · 64-bit) |
| [App ကို build လုပ်နည်း](#-app-ကို-build-လုပ်နည်း-build-the-macos-app) | `scripts/build_app.py` နဲ့ `.app` + `.dmg` ထုတ်နည်း |
| [ဘာကြောင့် ထူးခြားလဲ](#-ဘာကြောင့်-ထူးခြားလဲ-highlights) | ထူးခြားချက်များ |
| [လိုအပ်ချက်များ](#-လိုအပ်ချက်များ-requirements) | macOS, Python, disk, permission |
| [တစ်ချက်တည်း Run](#-တစ်ချက်တည်း-run-quick-start) | install → models → run |
| [အသုံးပြုနည်း](#-အသုံးပြုနည်း-usage) | frame, web panel, OCR engine, READ toggle |
| [ဘယ်လိုအလုပ်လုပ်လဲ](#-ဘယ်လိုအလုပ်လုပ်လဲ-how-it-works) | pipeline အသေးစိတ် |
| [AI Models နဲ့ Engine များ](#-ai-models-နဲ့-engine-များ) | download/build လုပ်နည်း၊ license |
| [Project ဖွဲ့စည်းပုံ](#-project-ဖွဲ့စည်းပုံ-project-structure) | ဖိုင်တစ်ခုချင်း တာဝန် |
| [Configuration](#-configuration) | `radio.json`, `region.json`, `toggle.json` |
| [Web API](#-web-api) | `/api/state`, `/api/start`, `/api/read`, `/api/settings` … |
| [CLI Reference](#-cli-reference) | `web_gui.py`, `radio_gui.py`, `watch.py` flags |
| [Tests](#-tests) | 375 tests ဘယ်လိုမောင်းမလဲ |
| [Troubleshooting](#-troubleshooting) | ပြဿနာဖြစ်ရင် ဘာစစ်မလဲ |
| [Privacy](#-privacy--security) | local-only, LAN သတိထားရမယ့်အချက် |
| [ကန့်သတ်ချက်များ / Roadmap](#-ကန့်သတ်ချက်များနဲ့-roadmap) | လက်ရှိ မလုပ်ရသေးတာ |
| [License & Credits](#-license--credits) | third-party license အားလုံး |

---

## ✨ ဘာကြောင့် ထူးခြားလဲ (Highlights)

- **Screen ပေါ်က ဘယ်စာတန်းမဆို** — browser, video player, Telegram, Zoom ဘာမဆို။ App ကို မခိုးဝင်ဘဲ
  သင်ရွေးထားတဲ့ rectangle ကိုပဲ ဖတ်တယ်။
- **အမြဲ မြန်မာအသံ** — English စာတန်းတွေကို VoxNexus-MT-0.6B နဲ့ မြန်မာလို ပြန်ဆိုပြီး Nara Mini v1
  (`shoon` voice) နဲ့ ဖတ်တယ်။ မြန်မာစာတန်းတွေကို တိုက်ရိုက်ဖတ်တယ်။ READ AS ကို မြန်မာ ပုံသေထားပြီး
  panel တွေကနေ ဖျောက်ထားတယ်။
- **ပြောစကားဆန်တဲ့ မြန်မာစာ** — TTS မဝင်ခင် translator ရဲ့ `သည်။` စာကြောင်းဆုံးတွေကို ပြောစကား `ပါတယ်။` နဲ့ `တယ်။`
  ထဲက တစ်ခုကို random ရွေးပြီး အစားထိုးတယ် (`ဖြစ်သည်။` → `ဖြစ်ပါတယ်။` / `ဖြစ်တယ်။`; `…ပါသည်။` → အမြဲ `…ပါတယ်။`) —
  စာဖတ်သလို မဟုတ်ဘဲ နားထောင်ရတာ သဘာဝကျပြီး ထပ်ခါတလဲလဲ ငြီးငွေ့စရာလည်း မဖြစ်တော့ဘူး။
- **OCR engine နှစ်မျိုး** — English: **Apple Vision** (`en-US`, ~60 ms, တိကျမှုမြင့်) · မြန်မာ:
  **BurVision-Lite PP-OCRv6** (PaddleOCR, 268-character Burmese + English dictionary)။ Panel ထဲကနေ (သို့)
  screen ပေါ် floating container ရဲ့ ဒုတိယအတန်း **မြန်မာ | English** ကနေ ရွေးတယ် — ရွေးလိုက်ရင် setting ကို သိမ်းပြီး
  watcher ကို အခြား engine နဲ့ ချက်ချင်း restart လုပ်တယ် (READ state ဆက်ထိန်း)။
- **Subtitle style ၂ မျိုး — Line / Phrase** — ကိုယ်ဖတ်မယ့် စာတန်းပုံစံအလိုက် ရွေးနိုင်တယ်၊
  run နေစဉ်အတွင်း **live** ပြောင်းလို့ရတယ် (restart မလို၊ READ မပြောင်း၊ queue နဲ့ repeat memory မပျက်)။
  **Line** (မူလ) = ဗီဒီယိုမှာပါပြီးသား subtitle / Telegram / creator captions
  (frame တစ်ခုလုံးကို subtitle တစ်ခုတည်းအဖြစ် ၂ frame မြင်တာနဲ့ ဖတ်) · **Phrase** = YouTube ရဲ့ rolling
  auto-captions (စကားစုတစ်ခုချင်းလာတာ၊ အောက်ကနေပြည့်ပြီး အပေါ်ကို scroll တက်တာ) — tank ထဲမှာ စာကြောင်းစုပြီး
  ပုဒ်ဖြတ်နဲ့ ဆုံးမှ တစ်ကြောင်းလုံးဖတ် (English `. ! ? …` · မြန်မာ `။ ၊`)။ Panel ရဲ့
  **Subtitle style** (သို့) pill ရဲ့ **Line | Phrase** ကနေ ရွေးတယ် (stdin `style X`, `--style X`, log `[style] subtitle style …`)။
- **Subtitle colour — အဖြူ / အဝါ (Auto · White · Yellow · GET eyedropper)** — မြန်မာ OCR က ရှာမယ့် စာသားအရောင်။
  **Auto** (မူလ) = အဖြူရော အဝါ/ရွှေရောင် subtitle တွေပါ ဖတ်တယ် (အရင်က အဖြူပဲ ရှာလို့ အဝါရောင် movie subtitle တွေ
  ကျော်သွားတယ်) · **White** = အဖြူပဲ · **Yellow** = အဝါ/ရွှေရောင်ပဲ · **GET** = screen ပေါ်က subtitle စာသားကို
  eyedropper (macOS colour loupe) နဲ့ နှိပ်ရွေးပြီး အဲဒီအရောင်ကို ယူတယ် (`#rrggbb`)။ Panel ရဲ့ **Subtitle colour**
  (သို့) pill ရဲ့ ထိပ်ဆုံးတန်း **COLOUR** (ဘယ်ဘက် click = Auto → White → Yellow လှည့် · ညာဘက် **GET** = loupe)
  ကနေ ရွေးတယ် — live ပြောင်း၊ restart မလို၊ READ/queue မပျက် (stdin `color X` / `pick`, `--subtitle-color X`,
  log `[color] subtitle colour …`)။ Apple Vision (English) အတွက် မလိုအပ်ပါ။
- **ရပ်လိုက်ရင် အသံ ချက်ချင်းရပ်** — READ ကို ပိတ်လိုက်တာနဲ့ မဖတ်ရသေးတဲ့ စာသားတွေ ရှင်းပြီး အခုဖတ်နေတဲ့
  စာကြောင်းကို ဖြတ်တယ် — ရပ်ထားချိန်မှာ ဘာစကားသံမှ မထွက်ဘူး။ READ ပြန်ဖွင့်ရင် လက်ရှိ subtitle ကို အသစ်ဖတ်တယ်။
- **ထပ်မဖတ်အောင် Text Tank** — OCR စာသားကို stability/dedupe စစ်ပြီး စာကြောင်းတစ်ကြောင်းကို တစ်ခါပဲ
  ဖတ်တယ်။ ပုဒ်ဖြတ်မပါတဲ့ စာကြောင်းကို ၂ frame တည်ငြိမ်မှ ဖတ်တယ် (မျက်နှာပြင်ကနေ ပျောက်သွားရင်လည်း flush လုပ်တယ်)။
  Style တစ်ခုတည်းသော tank တစ်ခုပဲ ရှိတယ် — style ကို ပြောင်းရင် completion policy ပဲ ပြောင်းတယ်။
- **READ button (screen ပေါ် floating)** — Start နှိပ်ရင် frame ချက်ချင်းပေါ်ပြီး သူ့ဘေးမှာ container လေး float
  ဖြစ်ပေါ်နေတယ် — အတန်းခြောက်တန်း ပါတယ် — ထိပ်ဆုံးတန်း **COLOUR** (subtitle colour — ဘယ်ဘက် **click** = Auto → White →
  Yellow လှည့်၊ ညာဘက် **GET** = screen ပေါ်က subtitle ကို eyedropper နဲ့ ရွေး — live ပြောင်း၊ restart မလို)၊ ဒုတိယတန်း
  **Line | Phrase** (subtitle style ရွေး — **click** = စိမ်းနဲ့ ပြ၊ live ပြောင်း၊ restart မလို)၊ တတိယတန်း
  **မြန်မာ | English** (OCR engine ရွေး — **click** = ရွေးထားတဲ့ engine ကို စိမ်းနဲ့ ပြ၊ setting သိမ်း + watcher restart)၊
  ပြီးရင် **READ** (**click** = ဖတ်/ရပ် toggle၊ စိမ်း = ဖတ်နေတယ် · ရွှေဝါ = ရပ်ထားတယ်)၊ **RECT** (rectangle overlay ကို
  **show/hide** လုပ်တဲ့ switch လေး — ပိတ်ထားရင် လုံးဝ မမြင်ရဘဲ click တွေ video ဆီ ဖြတ်သွားတယ်)၊ အောက်ဆုံးတန်း
  **Latest Subtitle** (**click** = စာအဟောင်း / မှားဖတ်ထားတာတွေကို tank နဲ့ speaker ထဲကနေ ရှင်းလင်းပြီး အခုဖတ်နေတဲ့
  အသံကိုပါ ရပ်စဲ၊ နောက်စာတန်းအတွက် အဆင်သင့်ဖြစ်စေတယ် — window ကူးတဲ့အခါ OCR မှားဖတ်သွားတဲ့ စာတွေအတွက်)။
  **Drag** ဆွဲရင် container ကို နေရာရွှေ့ (monitor ဘယ်ခုမဆို၊ နေရာကို `toggle.json` မှာ သိမ်း)။ Start ချိန်မှာ watcher က
  **ခေတ္တရပ်ထား**တယ် (OCR မလုပ်ဘူး) — READ ကို နှိပ်မှ rectangle ထဲက စာကို ဖတ်တယ်။ Video ကို ပြန်သွားဖို့ အချိန်ရအောင်။
  Web page ရဲ့ READ popup / `R` key၊ Latest Subtitle ခလုတ် / `C` key နဲ့ Tk READ checkbox + Latest Subtitle ခလုတ်ကလည်း
  တူတူ state/လုပ်ဆောင်ချက်ကိုပဲ ထိန်းတယ် (phone အတွက်)။
- **Web control panel** — production UI (status pill, Now reading, Controls, Text tank, Watcher log)၊
  phone ကနေလည်း ထိန်းချုပ်နိုင်တယ် (`--host 0.0.0.0`)။ Tk panel ("Subtitle Radio") လည်း ရနိုင်တယ် —
  နှစ်ခုလုံး `radio.json` နဲ့ `panel_core.py` ကို share လုပ်တယ်။
- **ခံနိုင်ရည်** — watcher crash ဖြစ်ရင် auto-restart (3 ကြိမ်အထိ)၊ parent watchdog (orphan process မကျန်)၊
  SIGTERM နဲ့ 0.1 s အတွင်း ပိတ်တယ်၊ settings ပြောင်းရင် watcher ကို sync restart လုပ်တယ်။
- **100% local** — model တွေ download ပြီးရင် internet မလိုဘဲ အလုပ်လုပ်တယ်။ စာသား/အသံ ဘယ်သူ့ဆီမှ မပို့ဘူး။
- **One-click setup** — `.venv/bin/python scripts/setup.py` (သို့) `mysub setup` က model folder ၄ ခုကို Hugging Face ကနေ
  download (gated VoxNexus-MT အတွက် token မေး)၊ translator engine build၊ Screen Recording permission စစ်၊ ပြီးရင်
  self-test (`demo.py`, translator, Apple Vision, GGUF checksum) ကို run တယ်။ `mysub check` က status ကို ပဲ ပြတယ်။
- **375 automated tests** — model မလိုဘဲ run လို့ရတဲ့ stdlib unittest suite။

---

## 📋 လိုအပ်ချက်များ (Requirements)

> **`.dmg` app သုံးသူများအတွက်:** အောက်က Python / disk / build tools ဘာမှ မလိုပါ — macOS 13+ (Apple Silicon) နဲ့
> **Screen Recording** permission ပဲ လိုတယ်။ အောက်ကတွေက source ကနေ run/build လုပ်သူများအတွက်ပါ။

| အရာ | လိုအပ်ချက် |
|---|---|
| **OS** | macOS on **Apple Silicon** (arm64) — macOS 27.2 (arm64) ပေါ်မှာ စမ်းသပ်ထားတယ် |
| **Python** | 3.13 (project ရဲ့ `.venv` က 3.13.12) |
| **Disk** | ~2 GB — models ~0.7 GB + `.venv` ~0.9 GB + built translator engine ~0.3 GB (source ကို build ပြီးရင် ဖျက်နိုင်တယ်) |
| **System permission** | **Screen Recording** — System Settings → Privacy & Security → Screen Recording မှာ Terminal (သို့) သင်သုံးတဲ့ IDE ကို ခွင့်ပြုပါ |
| **Tools (build only)** | `cmake`, `ninja` (`brew install cmake ninja`) — translator engine ကို build လုပ်ဖို့ပဲ |
| **Internet** | model download လုပ်ချိန်မှာပဲ လိုတယ်; run ပြီးရင် မလို |

---

## 🚀 တစ်ချက်တည်း Run (Quick start)

```bash
# 1) clone + virtualenv + dependencies
git clone https://github.com/kowinhtike/realtime-myanmar-subtitle-vision.git
cd realtime-myanmar-subtitle-vision
python3.13 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 2) one-click setup (တစ်ခါပဲ): models + translator engine + permission check + self-test
.venv/bin/python scripts/setup.py
#    သို့မဟုတ် mysub link လုပ်ပြီးရင်:   mysub setup        (status ကြည့်ဖို့: mysub check)
#    manual step တွေ → အောက်က "AI models" section

# 3) run — web panel ပွင့်လာမယ် → http://127.0.0.1:8765/
.venv/bin/python -u web_gui.py --autostart

# 4) (optional) macOS app + dmg ထုတ်ချင်ရင် → dist/RMSV.app + dist/RMSV-1.0.0.dmg
.venv/bin/python scripts/build_app.py
```

- **ပထမဆုံးအကြိမ်လား?** `mysub setup` (သို့) `.venv/bin/python scripts/setup.py` က model တွေ၊ translator engine ကို
  install လုပ်ပြီး Screen Recording စစ်ကာ self-test run တယ်။ `mysub check` က status ကိုပဲ ပြတယ်။ ပြန်မောင်းလို့ရတယ် —
  ရှိပြီးသားတွေကို ကျော်သွားတယ်။
- **Terminal ကနေ တစ်ချက်တည်း**: `ln -sf "$PWD/mysub" ~/.local/bin/mysub` (တစ်ခါပဲ) → ပြီးရင် ဘယ်နေရာကမဆို
  `mysub` လို့ ရိုက်ရုံနဲ့ server စပြီး browser ပွင့်တယ် (အသေးစိတ် → [Terminal command — `mysub`](#6-terminal-command--mysub))။
- Finder ကနေ double-click လုပ်ချင်ရင် **`Start Subtitle Radio Web.command`** ကို နှိပ်ပါ (web panel + autostart)။
- Browser ကို မဖွင့်စေချင်ရင် `--no-open`၊ တခြား port လိုရင် `--port 8800`၊ phone ကနေ ထိန်းချုပ်ချင်ရင်
  `--host 0.0.0.0` (LAN URL ကို print လုပ်တယ်)။
- ရပ်ချင်ရင် — page ထဲက **Stop** နှိပ်ပါ၊ ဒါမှမဟုတ် server ကို ပိတ်ရင်:
  `pkill -f "^\.venv/bin/python -u web_gui.py"` (watcher child ပါ ပိတ်သွားတယ်)။
- Tk panel သုံးချင်ရင်: `.venv/bin/python -u radio_gui.py --autostart` (web panel နဲ့ တစ်ချိန်တည်း autostart
  မလုပ်ပါနဲ့ — watcher နှစ်ခု ဖြစ်သွားမယ်)။
- စမ်းသပ်ချက် run: `.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests` → 375 tests OK။

---

## 🖥 အသုံးပြုနည်း (Usage)

### 1. Overlay frame (rectangle)

- Start နှိပ်ရင် မျက်နှာပြင်ပေါ်မှာ ဘောင်တစ်ခု ပေါ်လာတယ်။ **ရွှေ့ချင်ရင်**: rectangle အတွင်းပိုင်း ဘယ်နေရာမဆို
  နှိပ်ပြီး ဆွဲရွှေ့ပါ (cursor က လက်ပုံပြောင်းသွားတယ်)။ **အရွယ်ပြောင်းချင်ရင်**: ထောင့်/အစွန်း handle တွေကို ဆွဲပါ။
- Frame က cursor ရွှေ့နေတဲ့အချိန် / ဆွဲနေတဲ့အချိန်မှာ ထင်ရှားနေတယ်၊ 3 စက္ကန့်ငြိမ်ရင် 0.25 ထိ မှိန်သွားတယ် (မျဉ်းကြောင်း
  အနည်းငယ်သာ ကျန်တယ်)။ Floating READ container ရဲ့ အောက်တန်းက **RECT** switch က rectangle overlay ကို လုံးဝ
  ပျောက်စေတယ် (opacity 0 + click-through)၊ ပြန်နှိပ်ရင် ပြန်ပေါ်တယ် — capture က ထို region ကို ဆက်ဖတ်နေတယ်။
  Video ပေါ် click တွေ လုပ်တဲ့အခါ rectangle က click တွေကို စားနေတာကို ဒီ switch နဲ့ ပိတ်ထားလို့ရတယ်။
- **Esc** = watcher ကို ရပ်တယ်။ ရွှေ့/ပြောင်းတိုင်း `region.json` မှာ သိမ်းတယ် (နောက်တစ်ခါ ပြန်သုံးတယ်)။
  Monitor များစွာရှိရင် ဘယ် monitor မဆို ရွှေ့လို့ရတယ်၊ app တွေ ပြောင်းလည်း frame က ပေါ်နေတယ်။
- **READ container လေး (screen ပေါ် floating):** frame ပေါ်လာချိန် သူ့ monitor ရဲ့ ညာဘက်အောက်မှာ container လေး
  ပေါ်နေတယ် — ထိပ်ဆုံးတန်း **COLOUR** (ဘယ်ဘက် **click** = Auto → White → Yellow လှည့်၊ ညာဘက် **GET** = eyedropper
  loupe နဲ့ screen ပေါ်က subtitle စာသားကို နှိပ်ရွေး — စက်ဝိုင်း ၂ ခု/၁ ခုက လက်ရှိအရောင်ကို ပြ၊ စာသားက Auto/White/
  Yellow/#ffe000)၊ ဒုတိယတန်း **Line | Phrase** (**click** = subtitle style ရွေး — live ပြောင်း၊ စိမ်း = ရွေးထားတဲ့
  style)၊ တတိယတန်း **မြန်မာ | English** (**click** = OCR engine ရွေး၊ စိမ်း = ရွေးထားတဲ့ engine)၊ ပြီးရင်
  **READ** (**click** = READ on/off၊ စိမ်း = ဖတ်နေတယ် · ရွှေဝါ = ရပ်ထားတယ်)၊ **RECT** (**click** = rectangle overlay
  show/hide၊ စိမ်း = ပြ၊ မီးခိုး = ပျောက်)၊ အောက်ဆုံးတန်း **Latest Subtitle**
  (**click** = စာအဟောင်း / မှားဖတ်ထားတာတွေကို ရှင်းလင်းပြီး နောက်စာတန်းအတွက် အဆင်သင့်ဖြစ်စေ)၊ **drag** = နေရာရွှေ့
  (cursor က လက်ပုံပြောင်းတယ်၊ monitor ဘယ်ခုမဆို ရွှေ့လို့ရ၊ နေရာနဲ့ RECT state ကို `toggle.json` မှာ သိမ်းတယ်)။
  Frame လိုပဲ အားလုံးအပေါ် float ဖြစ်နေပြီး အမြဲမြင်ရတယ် (မှိန်မသွားဘူး)။
- ⚠️ Frame ကို **video စာတန်းရှိတဲ့ နေရာ** ပေါ်မှာပဲ ထားပါ။ Web panel page ပေါ် ရောက်နေရင် panel ရဲ့ စာသားတွေကို
  OCR ဖတ်သွားမယ်။

### 2. Web panel (http://127.0.0.1:8765/)

![RMSV App UI — web panel: Now reading, Controls, Text Tank, Watcher log, ထိပ်မှာ About · Guide · ကော်ဖီတိုက်ရန် · Stop listening](docs/shot-panel.jpg)

*App UI — control panel (Now reading · Controls · Text Tank · Watcher log)၊ ထိပ်ဘားမှာ About · Guide · အဝါရောင် ကော်ဖီတိုက်ရန် · Start/Stop listening။*

| အပိုင်း | ဘာလုပ်လဲ |
|---|---|
| **Top bar** | Status pill (အရောင် + စကားလုံး), uptime, **Start / Stop** button (Space key လည်း ရ) |
| **READ popup** | Page ရဲ့ ညာဘက်အောက်မှာ ပေါ်နေတဲ့ toggle — **ON** (စိမ်း) = rectangle ကို ဖတ်တယ် · **OFF** (ရွှေဝါ) = ရပ်ထားတယ်။ Screen ပေါ်က READ ခလုတ်နဲ့ တူတူ state။ `R` key လည်း ရ (phone ကနေ ထိန်းရင် သုံး) |
| **Now reading** | SPEAKING (အခုဖတ်နေတဲ့ စာသား), **HEARD BY OCR** (OCR ဖတ်လိုက်တာ), **SPOKEN IN BURMESE** (မြန်မာလို ပြန်ဆိုထား) |
| **Controls** | Speech speed (1.2×–1.6×, API နဲ့ 0.5–3.0) · OCR rate (1–10 fps) · OCR engine (**Burmese** / **English**) · Subtitle style (**Line** / **Phrase**, live) · Subtitle colour (**Auto** / **White** / **Yellow**, live + **Get colour** eyedropper) · Slow OCR when idle |
| **Text tank** | Ready to read · Holding · Playing / next up · Spoken — ဘယ်စာကြောင်း ဘယ်အဆင့်မှာ ရှိလဲ |
| **Watcher log** | watcher output (အရောင်ခွဲထားတယ်) · Hide `[tank]` · Copy · ↓ Latest |
| **Footer** | Frame rectangle, "Space = start / stop · R = READ on / off", settings `radio.json` မှာ သိမ်းတယ် |

Status pill မှာ မြင်ရနိုင်တဲ့ စကားလုံးများ:

- `OFF AIR` — မလုပ်နေဘူး
- `STARTING…` → `PAUSED — READ is off` — watcher စပြီး frame + READ ခလုတ် ပေါ်ပြီ၊ ဒါပေမဲ့ READ ကို မဖွင့်သေးသရွေ့ OCR မလုပ်ဘူး
  (log ထဲမှာ `[gate] reading paused`)
- `ON AIR — listening` / `ON AIR — queued` / `ON AIR — speaking` — READ ဖွင့်ထားပြီး အလုပ်လုပ်နေပြီ (log ထဲမှာ `[gate] reading on`)
- `ON AIR — idle (OCR 2s)` — စာတန်းမထွက်တာ 10 စက္ကန့်ကြာလို့ OCR ကို 2 စက္ကန့်တစ်ခါ နှေးထားတယ် (စာသားပြန်ပေါ်ရင်
  အလိုလို `listening` ပြန်ဖြစ်တယ်)
- `STOPPING…` → `OFF AIR` — Stop နှိပ်ပြီး watcher ပိတ်နေတယ်

**Phone / တခြား device ကနေ ထိန်းချုပ်ချင်ရင်:**

```bash
.venv/bin/python -u web_gui.py --host 0.0.0.0 --autostart
# print ဖြစ်တဲ့ "phone / other device on the same Wi-Fi: http://192.168.x.x:8765/" ကို phone browser မှာ ဖွင့်ပါ
```

> LAN ပေါ်က အခြားသူတွေလည်း panel ကို ရောက်နိုင်တယ် (login မရှိ)။ ယုံကြည်ရတဲ့ Wi-Fi မှာပဲ သုံးပါ။

### 3. OCR engine ရွေးချယ်ခြင်း

| OCR engine | ဘာသုံးလဲ | ဖတ်ပြီးရင် ဘာဖြစ်လဲ |
|---|---|---|
| **English** | Apple Vision (`--engine vision --lang en-US`) | VoxNexus-MT နဲ့ မြန်မာလို ပြန်ဆို → `shoon` voice နဲ့ ဖတ် |
| **Burmese** | BurVision-Lite PP-OCRv6 (`--engine burmese`) | မြန်မာစာကို တိုက်ရိုက် ဖတ် |

- Panel ထဲက **OCR ENGINE** (သို့) screen ပေါ် floating container ရဲ့ ဒုတိယအတန်း **မြန်မာ | English** ကနေ ရွေးရတယ်
  (auto-detect မရှိဘူး — တမင် မထည့်ထားပါ)။ ရွေးလိုက်ရင် `radio.json` ကို သိမ်းပြီး watcher ကို အခြား engine နဲ့
  sync restart လုပ်တယ် (READ state ဆက်ထိန်း၊ log `[ocr] engine english` / `[ocr] engine burmese`)။
- English mode မှာ `--translate` ကို **အမြဲ** ပေးတယ်။ READ AS ကို မြန်မာ ပုံသေထားလို့ `radio.json` ထဲက
  `"translate": false` ကို လျစ်လျူရှုတယ်၊ `POST /api/settings {"translate": false}` ကို HTTP 400 နဲ့ ပယ်တယ်။
- Apple Vision က မြန်မာစာ မဖတ်နိုင်ဘူး; BurVision က English မှာ အားနည်းတယ် — ဒါကြောင့် ကိုယ်ဖတ်မယ့် စာတန်း
  ဘာသာစကားအလိုက် ရွေးပါ။

### 3b. Subtitle style — Line / Phrase (စာတန်းပုံစံ ၂ မျိုး)

စာတန်း (subtitle) တွေက ပေါ်လာပုံ နှစ်မျိုးရှိတယ် — **စာကြောင်းပြည့်** (ဗီဒီယိုမှာပါပြီးသား subtitle၊ Telegram၊ creator captions)
နဲ့ **စာတစ်လုံးချင်း ဝင်လာတဲ့** (YouTube auto-captions)။ RMSV က style ၂ မျိုးနဲ့ အဲ့ဒီနှစ်မျိုးလုံးကို ကိုင်တွယ်တယ် —
**tank တစ်ခုတည်း** သုံးပြီး style က completion policy ကိုပဲ ပြောင်းတယ် (style တစ်ခုစီအတွက် tank သီးသန့် မလို)။
(အရင် ရှိခဲ့တဲ့ **Auto** ရောနှော style ကို ဖျက်လိုက်ပြီ — `radio.json` ထဲမှာ `"style": "auto"` ကျန်နေရင် Line ကို ပြန်ကျတယ်။)

| Style | ဘယ်အတွက် | ဘယ်လိုဖတ်လဲ |
|---|---|---|
| **Line** (မူလ) | ဗီဒီယိုမှာပါပြီးသား subtitle · SRT · Telegram · creator captions | Frame တစ်ခုလုံးကို **subtitle တစ်ခုတည်း** အဖြစ် ဖတ် — ၂ frame ဆက်တူတာနဲ့ ဖတ်ပြီး၊ ပုဒ်ဖြတ်နဲ့ ဆုံးရင် ပထမ frame မှာပဲ ဖတ်။ ပုဒ်ဖြတ်မပါဘဲ ပျောက်သွားရင် flush လုပ်ဖတ်။ **ဖတ်ပြီးသား block က screen ပေါ်မှာ ရှိနေသရွေ့ ဘယ်တော့မှ ထပ်မဖတ်** (static caption ကို ၁၀ စက္ကန့်တိုင်း ထပ်မဖတ်တော့) |
| **Phrase** (Phrase mode) | YouTube ရဲ့ rolling auto-captions — စကားစုတစ်ခုချင်းလာတာ · စာတစ်ကြောင်းဆုံးတာ · အောက်ကနေပြည့်ပြီး အပေါ်ကို scroll တက်တာ | Tank ထဲမှာ **စာကြောင်းတစ်ကြောင်းလုံး စုဆောင်း**ပြီး ပုဒ်ဖြတ်နဲ့ ဆုံးမှ TTS ကို ပို့တယ် — English OCR: `. ! ? …` (3.5, Mr., U.S., e.g. လိုဟာ မဖြတ်) · မြန်မာ OCR: `။` နဲ့ `၊`။ Window တစ်ခုမှာ စာကြောင်းနှစ်ကြောင်းပါရင် နှစ်ကြောင်းခွဲပို့တယ်။ ပုဒ်ဖြတ်မပါဘဲ ပျောက်သွား / screen blank / caption အသစ်စ / ~1.2 s ငြိမ် / ၂၅ လုံးကျော် (last comma မှာဖြတ်) ရင် flush — ၂ frame သို့မဟုတ် ယုံကြည်မှုရှိတဲ့ frame တစ်ခုနဲ့ confirm ဖြစ်မှသာ |

- **Line mode — screen ပေါ်ရှိနေတဲ့ စာတန်းကို တစ်ခါပဲဖတ်** — block တစ်ခုကို queue ထဲထည့်ပြီးတာနဲ့ tank က အဲ့ဒါကို
  "screen ပေါ်မှာ ရှိနေတဲ့ block" (`_line_committed`) အဖြစ် မှတ်ထားတယ်။ တူတဲ့ block (သို့) OCR မှားဖတ်ထားတဲ့
  နီးစပ်တဲ့ block (similarity ≥ 0.85) screen ပေါ်မှာ ရှိနေသရွေ့ **ဘယ်လောက်ကြာကြာ ထပ်မဖတ်ဘူး** — static caption ကို
  `memory_ttl` (၁၀ စက္ကန့်) တိုင်း ထပ်မဖတ်တော့ဘူး။ မှတ်ဉာဏ်ကို ရှင်းတဲ့အခါ — screen က **frame ၂ ခုဆက်တိုက် blank** ဖြစ်လို့
  စာတန်း တကယ်ပျောက်သွားရင် (ပြန်ပေါ်လာရင် အသစ်အတိုင်း ပြန်ဖတ်) · block အသစ်တစ်ခုက အစားထိုးရင် · **Latest Subtitle**
  (`clear()`) နှိပ်ရင် · style ပြောင်းရင်။ Blank တစ် frame ပဲ (OCR glitch) ဆိုရင် မှတ်ဉာဏ် မရှင်းဘူး။
- **Live ပြောင်းလို့ရ** — run နေစဉ်အတွင်း pill ရဲ့ **Line | Phrase** တန်း (သို့) panel ရဲ့ **Subtitle style**
  (သို့) `POST /api/settings {"style": "stream"}` (သို့) stdin `style line`။ Watcher ကို **restart မလုပ်ဘူး**၊ READ state
  မပြောင်းဘူး၊ queue ထဲက စာတွေနဲ့ ဖတ်ပြီးသား repeat memory ဆက်ရှိတယ် (ဖတ်ပြီးသားကို ပြန်မဖတ်)။ Log ထဲမှာ
  `[style] subtitle style line` ပေါ်တယ်။
- Setting ကို `radio.json` (`"style"`) မှာ သိမ်းတယ်၊ နောက် Start မှာ `--style X` နဲ့ ပြန်သုံးတယ်။
- Tk panel မှာ **SUBTITLE STYLE** (Line / Phrase) ခလုတ်တွေရှိတယ် — web panel နဲ့ တူတူ live ပြောင်းတယ်။
- **Subtitle colour (Burmese OCR) — Auto / White / Yellow / GET eyedropper** — မြန်မာ subtitle တွေမှာ အဖြူရော အဝါ/ရွှေရောင်
  စာသားတွေပါ ပါတယ်။ BurVision line splitter က အရင် **အဖြူ/အရောင်မဲ့** glyph တွေပဲ ရှာလို့ အဝါရောင် movie subtitle တွေ
  ကျော်သွားတယ်။ အခု glyph mask မှာ class ၂ ခု ရှိတယ် — **white** (chroma ≤ 40, gray ≥ 180) နဲ့ **yellow/gold**
  (V ≥ 170, R ≥ 180, G ≥ 140, R−B ≥ 60, G−B ≥ 50, |R−G| ≤ 70 — ဖျော့ဖျော့အဝါရော ရွှေရောင်ပါ) — နဲ့ **Auto** (မူလ) က
  နှစ်ခုလုံးကို ရှာတယ်။ **White** / **Yellow** က တစ်မျိုးပဲ ရှာတယ်။ **GET** (eyedropper) က macOS colour loupe
  (`NSColorSampler`) ဖွင့်ပြီး screen ပေါ်က subtitle စာသားကို နှိပ်လိုက်တဲ့ pixel အရောင်ကို `#rrggbb` အနေနဲ့ ယူတယ် —
  hue ±26°, saturation နဲ့ brightness နှိုင်းယှဉ်ပြီး ဖတ်တယ် (အဖြူ/မီးခိုးရောင်ကို ရွေးရင် white class ကို သုံးတယ်)။
  Live ပြောင်းတယ် — restart မလို၊ READ/queue/repeat memory မပျက် (stdin `color X` / `pick`, `--subtitle-color X`,
  log `[color] subtitle colour …`)။ Setting ကို `radio.json` (`"subtitle_color"`) မှာ သိမ်းတယ်။ Apple Vision (English)
  အတွက် ဒါ မလိုအပ်ပါ (Vision က အဝါရောင်ကို ကိုယ်တိုင် ဖတ်တယ်)။
- **Used-text tank (ဖတ်ပြီးသား စာမှတ်ဉာဏ်)** — Speaker က TTS မလုပ်ခင် စာကြောင်းတိုင်းကို နောက်ဆုံးဖတ်ပြီးသား စာသား ၁၀ ကြောင်းနဲ့
  (၈ စက္ကန့်အတွင်း) နှိုင်းယှဉ်တယ် — တူတာကို ကျော်၊ အရှေ့ပိုင်း ထပ်နေရင် အသစ်အဆုံးပိုင်းကိုပဲ ဖတ် (`[dup] skipped:` /
  `[dup] trimmed:` log)။ Phrase mode မှာ OCR မှားဖတ်လို့ စာကြောင်းတစ်ခု နှစ်ခါဖတ်မိတာကို ဒါနဲ့ ကာကွယ်တယ်။
  "we", "no" လို စကားလုံးတိုတွေက ချက်ချင်း ထပ်မှသာ ကျော်တယ် — နောက်ပိုင်း တကယ်ပြန်ပါလာရင် ပြန်ဖတ်တယ်။ Latest Subtitle က ဒါကိုပါ ရှင်းတယ်။
- **Phrase mode အတွက် OCR rate** — **2 fps** (သို့) **1 fps** က ပိုသင့်တော်တယ် (panel ရဲ့ OCR rate မှာ 1 fps ပါ ရွေးလို့ရပြီ)။
  Frame တစ်ခုချင်း OCR မှားချက်ကို fuzzy overlap နဲ့ ကိုင်တွယ်ပြီး စာသားက မျက်နှာပြင်ပေါ် ရှိနေသေးရင် နောက်
  frame ရဲ့ မှန်ကန်တဲ့ reading က အရင်ဟာကို အစားထိုးတယ်။ 1 fps မှာ စောင့်ချိန် မရှည်အောင် ယုံကြည်မှုရှိတဲ့
  frame တစ်ခုတည်းနဲ့ လက်ခံတယ်။ ဖတ်ပြီးသား စာကြောင်းတွေကို မှတ်ထားတာကြောင့် scroll လုပ်ရင်း ပြန်ဖတ်မိတာ မရှိဘူး။

### 4. READ button (OCR ကို ဘယ်ချိန်စဖတ်မလဲ)

- **Start** နှိပ်တိုင်း (web button, Space, `/api/start`, `/api/toggle`, Tk START, `--autostart`) watcher ကို
  `--start-paused` နဲ့ ဖွင့်တယ်။ Frame နဲ့ **READ** ခလုတ်လေး ချက်ချင်းပေါ်တယ်၊ ဒါပေမဲ့ watcher က **ခေတ္တရပ်ထား**တယ် —
  status pill က `PAUSED — READ is off`၊ log ထဲမှာ `[gate] reading paused`။ ဒီအချိန်မှာ စာတန်းမဖတ်ဘူး၊ အသံမထွက်ဘူး။
- **Screen ပေါ်က READ container** (frame လိုပဲ float ဖြစ်နေတဲ့ အတန်းငါးတန်း pill — monitor ဘယ်ခုမဆို ရွှေ့လို့ရ):
  - **Line / Phrase ကို click** (ထိပ်ဆုံးအတန်း) → subtitle style ပြောင်း (live — restart မလို၊ READ မပြောင်း၊
    log `[style] subtitle style line` / `stream`)။ Panel က setting ကို သိမ်းတယ်၊ queue နဲ့ ဖတ်ပြီးသား repeat memory
    ဆက်ထိန်းတယ် (ဖတ်ပြီးသားကို ပြန်မဖတ်)။ Web/Tk panel ရဲ့ **Subtitle style** နဲ့ တူတူ setting ပဲ။
  - **မြန်မာ / English ကို click** (ဒုတိယအတန်း) → OCR engine ပြောင်း (စိမ်း = ရွေးထားတဲ့ engine၊ log `[ocr] engine
    english` / `[ocr] engine burmese`)။ Panel က setting ကို သိမ်းပြီး watcher ကို အခြား engine နဲ့ ချက်ချင်း restart
    လုပ်တယ် — READ state ဆက်ထိန်းတယ် (ON ဆိုရင် ချက်ချင်း ဆက်ဖတ်၊ OFF ဆိုရင် ရပ်ထားတယ်)။ Web/Tk panel ရဲ့
    OCR ENGINE ရွေးချယ်မှုနဲ့ တူတူ setting ပဲ။
  - **READ ကို click** → READ on/off (စိမ်း = `ON AIR — listening`၊ log `[gate] reading on` · ရွှေဝါ =
    `PAUSED — READ is off`၊ log `[gate] reading paused`)။ **READ ပိတ်တာနဲ့ အသံ ချက်ချင်းရပ်တယ်** — ရပ်ထားချိန်မှာ
    speaker က ဘာမှမဖတ်ဘဲ စောင့်နေပြီး watcher က မဖတ်ရသေးတာတွေအားလုံး (tank ထဲက စာသား၊ TTS အတွက် queue ထဲက
    စာကြောင်းတွေ၊ ဖွင့်ဖို့ စောင့်နေတဲ့ WAV တွေ) ကို ရှင်းပြီး အခုဖတ်နေတဲ့ စာကြောင်းကိုပါ ဖြတ်တယ် (Latest Subtitle နဲ့
    အတူတူ clear၊ log `[reset] old text cleared (queued N, speaking M)`)။ READ ပိတ်ချိန်မှာ OCR လုပ်နေဆဲ frame ကိုလည်း
    tank ထဲ မထည့်တော့ဘူး။ READ ပြန်ဖွင့်ရင် screen ပေါ်မှာ ရှိနေတဲ့ subtitle ကို အသစ်အတိုင်း ပြန်ဖတ်တယ် (repeat
    memory ကိုပါ ရှင်းထားလို့)။ Web popup / `R` key / Tk / API ကနေ ပြောင်းလည်း pill က အလိုလို sync ဖြစ်တယ်။
  - **RECT ကို click** → rectangle overlay show/hide (စိမ်း = ပြ၊ မီးခိုး = ပျောက်၊ log `[rect] rectangle shown` /
    `[rect] rectangle hidden`)။ ပိတ်ထားရင် လုံးဝ မမြင်ရဘဲ **click-through** ဖြစ်တယ် (`setIgnoresMouseEvents_`) —
    video ပေါ် click တွေ မစားတော့ဘူး၊ ဖတ်တာကတော့ ဆက်လုပ်နေတယ်။ State ကို `toggle.json` (`"rect"`) မှာ သိမ်းပြီး
    နောက်တစ်ခါ စတင်ချိန် ပြန်သုံးတယ်။
  - **Latest Subtitle ကို click** → စာအဟောင်း / မှားဖတ်ထားတာတွေကို ရှင်းပြီး အသစ်အတွက် အဆင်သင့်ဖြစ်စေတယ် (log
    `[reset] old text cleared (queued N, speaking M)`)။ မဖတ်ရသေးတာတွေအားလုံး — tank ထဲက စာကြောင်းတွေ၊ အသံထွက်ဖို့
    စောင့်နေတဲ့ WAV တွေ — ကို ဖျက်တယ်၊ အခု ဖတ်နေတဲ့ အသံကိုလည်း ချက်ချင်းရပ်တယ်၊ repeat memory ကိုပါ ရှင်းတယ် — ဒါကြောင့်
    နောက်ပေါ်လာမယ့် စာတန်းကို ပုံမှန်အတိုင်း ဖတ်တယ် (အရင်က ဖတ်ဖူးတဲ့ စာသားဖြစ်လည်း ပြန်ဖတ်တယ်)။ Window ကူးလို့ OCR မှား
    ဖတ်သွားတဲ့အခါ သုံးပါ။ Panel တွေရဲ့ HEARD / TRANSLATED / NOW READING / tank ကိုပါ `[reset]` စာကြောင်းနဲ့ တစ်ခါတည်း
    ရှင်းပေးတယ်၊ idle (2 s) OCR ကနေ ပုံမှန် rate ကို ချက်ချင်း ပြန်ပြောင်းတယ်။
  - **drag** → container ကို နေရာရွှေ့ (cursor က လက်ပုံပြောင်း၊ 3 px ထက်ပိုရွှေ့မှ drag — နေရာကို `toggle.json`
    မှာ သိမ်းတယ်)။ သိမ်းထားတဲ့နေရာ မျက်နှာပြင်ပေါ် မရှိတော့ရင် frame ရှိတဲ့ monitor ရဲ့ ညာဘက်အောက်ကို ပြန်ရောက်တယ်။
  - Esc နှိပ်ရင် watcher ရပ်တယ် (frame နဲ့ တူတူ)။
- Web panel: ညာဘက်အောက်က **READ** popup ခလုတ် (သို့) **`R`** key — screen ပေါ်က ခလုတ်နဲ့ တူတူ state (phone ကနေ
  ထိန်းချင်ရင် သုံး)၊ အပေါ်က **Latest Subtitle** ခလုတ် (သို့) **`C`** key။ Tk panel: **READ** Checkbutton (watcher
  run နေမှ အလုပ်လုပ်တယ်) နဲ့ **Latest Subtitle** ခလုတ်။
- API: `POST /api/read {"on": true|false}` · `POST /api/reset` (Latest Subtitle) · `POST /api/color/pick` (Get colour — watcher ရဲ့ pill က eyedropper loupe ဖွင့်) · `/api/state` ရဲ့ `"read"` field
  (true = ဖတ်နေတယ်)။
- Run နေစဉ် setting ပြောင်းလို့ (သို့) crash ဖြစ်လို့ restart ဖြစ်ရင် **READ အခြေအနေကို ဆက်ထိန်းတယ်** —
  ON ဆိုရင် ချက်ချင်း ဆက်ဖတ်တယ်၊ OFF ဆိုရင် ရပ်ထားတယ်။
- Gate protocol: watcher ရဲ့ stdin က `read on` / `read off` line တွေကို လက်ခံတယ်။ Stdin ပိတ်သွားရင် (EOF)
  နောက်ဆုံးအခြေအနေအတိုင်း ဆက်နေတယ်။ `--start-delay S` (default `0`) ကို တိုက်ရိုက် CLI သုံးသူတွေအတွက်
  ချန်ထားတယ် — panel တွေက မသုံးတော့ဘူး။

### 5. Tk panel (`.venv/bin/python -u radio_gui.py --autostart`)

Web panel နဲ့ တူတူ logic — status pill, START/STOP, **READ** Checkbutton (အမှန်ခြစ်မှ rectangle ကို ဖတ်တယ်), speech speed,
OCR rate, OCR ENGINE (Burmese / English), SUBTITLE STYLE (Line / Phrase — live switch), "Slow OCR when no subtitle (10s → 2s)" toggle, TEXT TANK,
TRANSLATED → BURMESE, FRAME info။ Settings ကို `radio.json` တူတူ သိမ်းတယ်။ Web panel နဲ့ တစ်ပြိုင်နက် မဖွင့်ပါနဲ့။

### 6. Terminal command — `mysub`

Project ထဲက `mysub` launcher ကို `~/.local/bin` (PATH ထဲမှာ ရှိပြီးသား) မှာ symlink ချိတ်ထားလို့ **ဘယ် directory
ကမဆို** `mysub` လို့ ရိုက်ရုံနဲ့ web panel server ကို စနိုင်တယ်:

```bash
ln -sf "$PWD/mysub" ~/.local/bin/mysub    # တစ်ခါပဲ (project folder ထဲမှာ)
mysub                                     # server စ + browser ဖွင့် (http://127.0.0.1:8765/)
```

| Command | ဘာလုပ်လဲ |
|---|---|
| `mysub` | Server စ (watcher autostart) + browser ဖွင့်။ Server run နေပြီးသားဆိုရင် browser ကို ပဲ ပြန်ဖွင့်တယ် |
| `mysub --no-open` | Browser မဖွင့်ဘဲ server စ |
| `mysub --port 8800` | တခြား port နဲ့ စ (`--host 0.0.0.0` စတဲ့ တခြား `web_gui.py` flag တွေလည်း ပေးလို့ရ) |
| `mysub stop` | Server နဲ့ watcher child ကို ရပ် |
| `mysub status` | Run နေလား၊ status, settings, region ကို ပြ |
| `mysub setup` | One-click setup / first-run check — model တွေ download (gated VoxNexus-MT အတွက် Hugging Face token မေး)၊ translator engine build၊ Screen Recording စစ်၊ self-test run။ ပြန်မောင်းလို့ရတယ် — ရှိပြီးသားကို ကျော်တယ် |
| `mysub check` | Read-only status report (alias `mysub doctor`) — ဘာမှ download/ပြောင်းမလုပ်ဘူး၊ တစ်ခုခုလိုနေရင် exit 1 |
| `mysub --help` | အသုံးပြုနည်း |

- `mysub` က foreground မှာ run တယ် — terminal မှာ **Ctrl+C** နှိပ်ရင် (သို့) window ပိတ်ရင် server + watcher ပိတ်သွားတယ်။
  တခြား terminal ကနေ ရပ်ချင်ရင် `mysub stop` ကို သုံးပါ။
- `mysub` ကို ဘယ် folder ကမဆို ရိုက်လို့ရအောင် symlink က project ရဲ့ တကယ့် path ကို resolve လုပ်တယ်။

---

## ⚙ ဘယ်လိုအလုပ်လုပ်လဲ (How it works)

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

1. **Capture** — `capture.py` (mss) က `region.json` rectangle ကို frame တစ်ခုချင်း ဖမ်းတယ် (default 3 fps)။
2. **OCR** — `ocr.py` (Apple Vision, English) သို့ `ocr_burmese.py` (BurVision-Lite PP-OCRv6, မြန်မာ)။
3. **Text Tank** (`text_tank.py`) — OCR စာသားကို သန့်ရှင်းရေး + duplicate/stability စစ်တယ်။ စာကြောင်းတစ်ကြောင်း
   တည်ငြိမ်မှ (`stable` 2 frames) ရှိမှ၊ ဒါမှမဟုတ် English စာကြောင်း `. ! ? …` နဲ့ ဆုံးမှ queue ထဲ ထည့်တယ်။
   ပုဒ်ဖြတ်မပါတဲ့ စာကြောင်းကို `stable` 2 frames တည်ငြိမ်မှ ဖတ်တယ် (ပျောက်သွားရင်လည်း flush လုပ်တယ်)။
4. **Translate at TTS** (`translator.py` + `Speaker._speech_text()`) — **tank ထဲမှာ OCR စာသားကိုပဲ သိမ်းတယ်**။
   Speaker က queue ထဲက စာကြောင်းတစ်ကြောင်းကို ယူတိုင်း **တစ်ခါပဲ** VoxNexus-MT-0.6B (eng_Latn → mya_Mymr)
   နဲ့ မြန်မာလို ပြန်ဆိုပြီး TTS ဆီ ပို့တယ်။
   *ဘာကြောင့် tank ရှေ့မှာ မပြန်ဆိုတာလဲ?* — MT output က တစ်ခါတစ်ရံ နည်းနည်းပြောင်းတတ်လို့ OCR က စာသားအသစ်လို့
   ထင်ပြီး ထပ်ခါထပ်ခါ ဖတ်မိတတ်တယ်။ Tank ကို OCR စာသားနဲ့ ထိန်းပြီး TTS မတင်ခင် တစ်ဆင့်မှာပဲ ဘာသာပြန်ခြင်းက
   အဲဒီပြဿနာကို ရှင်းတယ်။
5. **TTS** (`tts_nara.py`) — Nara Mini v1 ONNX (`models/nara-mini-v1/onnx/shoon/`), voice `shoon`, speed 0.5–3.0,
   AVFoundation နဲ့ ဖွင့်တယ်။ English/Latin စာသားအတွက် num2words, မြန်မာဂဏန်းအတွက် my_numbers သုံးတယ်။
6. **Panel protocol** — `watch.py` က stdout ပေါ်မှာ line protocol နဲ့ ရေးတယ် (`watching:`, `[HH:MM:SS] OCR text`,
   `[my] မြန်မာ`, `>> speak:`, `[tank] {json}`, `[gate] reading paused|on`, `[ocr] engine burmese|english`);
   `panel_core.PanelState.feed(line)` က ဖတ်ပြီး status/heard/translated/speak/tank/reading/ocr ကို update လုပ်တယ်။ Panel တွေက watcher ရဲ့ stdin ထဲ `read on` / `read off`
   ရိုက်ထည့်ပြီး READ ကို ထိန်းချုပ်တယ်။ Web panel က `/api/state` နဲ့ 0.5 s တစ်ခါ poll လုပ်တယ်။

---

## 🧠 AI models နဲ့ Engine များ

Model ဖိုင်တွေ (နဲ့ build လုပ်ထားတဲ့ translator engine) က ကြီးလွန်းတာရော license သီးခြားရှိတာရောကြောင့် git ထဲ
မထည့်ထားပါ (`.gitignore` ထဲမှာ `models/`, `vendor/`)။ အောက်က လမ်းညွှန်အတိုင်း ကိုယ်တိုင် ဆွဲချ/build လုပ်ပါ။

> **One-click နည်း:** `.venv/bin/python scripts/setup.py` (သို့) `mysub setup` က အောက်က *Setup (တစ်ခါပဲ)* step အားလုံးကို
> အစားလုပ်ပေးတယ် — download, gated model token မေးတာ, engine build, Screen Recording စစ်တာ, self-test။ `mysub check` က
> ဘာရှိပြီးသားလဲ ပဲ ပြတယ်။ Manual step တွေကို ဒီအတိုင်း ချန်ထားတယ်။

| Component | Folder | Source | License |
|---|---|---|---|
| **BurVision-Lite PP-OCRv6 v0.1** (မြန်မာ OCR) | `models/burvision/` | HF [`htoomyattun/BurVision-Lite-PPOCRv6-v0.1`](https://huggingface.co/htoomyattun/BurVision-Lite-PPOCRv6-v0.1) | **CC-BY-NC-SA-4.0** (non-commercial) |
| **PaddleOCR** (ppocr code) | `models/PaddleOCR/` | [`PaddlePaddle/PaddleOCR`](https://github.com/PaddlePaddle/PaddleOCR) | Apache-2.0 |
| **Nara Mini v1** (TTS, `shoon`) | `models/nara-mini-v1/` | HF [`YeeNyunn/nara-mini-v1`](https://huggingface.co/YeeNyunn/nara-mini-v1) | Apache-2.0 (Kokoro + VoxCPM2 attribution) |
| **VoxNexus-MT-0.6B Q4_0** (EN→MY) | `models/voxnexus-mt/` | HF [`voxnexusai/VoxNexus-MT-0.6B-GGUF`](https://huggingface.co/voxnexusai/VoxNexus-MT-0.6B-GGUF) — **gated** | VoxNexus MT Community License 1.0 + Gemma Terms |
| **voxnexus-mt.cpp v0.1.3** (engine) | `vendor/voxnexus-mt/` | [`VoxNexusAI/voxnexus-mt.cpp`](https://github.com/VoxNexusAI/voxnexus-mt.cpp) | MIT |

### Setup (တစ်ခါပဲ)

```bash
.venv/bin/pip install -U "huggingface_hub[cli]"     # hf command
.venv/bin/hf auth login                              # VoxNexus repo က gated — HF page မှာ terms လက်ခံထားရမယ်

# 1) BurVision OCR (မြန်မာ)  → models/burvision/
.venv/bin/hf download htoomyattun/BurVision-Lite-PPOCRv6-v0.1 --local-dir models/burvision

# 2) PaddleOCR code → models/PaddleOCR/  (ocr_burmese.py က sys.path နဲ့ import လုပ်တယ်)
git clone --depth 1 https://github.com/PaddlePaddle/PaddleOCR.git models/PaddleOCR

# 3) Nara Mini v1 TTS → models/nara-mini-v1/
.venv/bin/hf download YeeNyunn/nara-mini-v1 --local-dir models/nara-mini-v1

# 4) VoxNexus-MT GGUF (gated) → models/voxnexus-mt/
.venv/bin/hf download voxnexusai/VoxNexus-MT-0.6B-GGUF VoxNexus-MT-0.6B-Q4_0.gguf --local-dir models/voxnexus-mt
#   LICENSE · NOTICE · GEMMA_TERMS · SHA256SUMS တို့ကိုလည်း ထို folder ထဲ ကူးထည့်ပါ (HF repo ထဲမှာ ရှိတယ်)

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
cd ../..   # vendor/voxnexus-mt.cpp source+build ကို ဖျက်ချင်ရင် ဖျက်နိုင်တယ် (bin+lib ပဲ လိုတယ်)
```

> **အရေးကြီး:** VoxNexus-MT GGUF က T5Gemma 2 အခြေခံဖြစ်လို့ **upstream llama.cpp / Ollama / LM Studio တို့
> မဖွင့်နိုင်ပါ** — `voxnexus-mt.cpp` engine ကိုပဲ သုံးရတယ်။
> Translator မရှိရင် (သို့) model မရှိရင် watcher က `translate: OFF (…)` လို့ print ပြီး English စာသားကို
> English အသံနဲ့ပဲ ဖတ်မယ် (ကျန်တာ ဆက်အလုပ်လုပ်တယ်)။

### Model ဖိုင်တွေ ဘယ်မှာရှိရမလဲ (အတိုချုပ်)

```
models/
├── burvision/        v6small_w1280.yml · best_accuracy.pdparams · my_dict_v1_268.txt · config.json
├── PaddleOCR/        ppocr/ (PaddleOCR source — sys.path import)
├── nara-mini-v1/     synthesize.py · frontend/ · onnx/shoon/{encoder.onnx, decoder.onnx, voice.json}
└── voxnexus-mt/      VoxNexus-MT-0.6B-Q4_0.gguf (362,850,848 bytes) · LICENSE · NOTICE · GEMMA_TERMS
vendor/
└── voxnexus-mt/      bin/voxnexus-mt-cli · lib/libvoxnexus-mt*.dylib, libllama*.dylib, libggml*.dylib
```

---

## 🗂 Project ဖွဲ့စည်းပုံ (Project structure)

| ဖိုင် | တာဝန် |
|---|---|
| `launcher.py` | macOS app entry point — single-instance lock, `WebPanel` + free port, Dock app window (`NSWindow` + `WKWebView`) loading the local panel, About/Reload menus, `--browser` fallback, `/api/quit` callback |
| `paths.py` | Path resolution — dev checkout vs bundled `RMSV.app` (`RMSV_BUNDLED=1`), `data_dir()` (`~/Library/Application Support/RMSV` when bundled), `models_dir()`, `vendor_dir()`, `web_dir()`, `log_dir()` |
| `backends/` | Platform adapters (`overlay_*`, `ocr_english_*`, `audio_*`, `permissions_*`, `process.py`) + `platform_name()` / `available(kind)`; macOS implemented, Windows stubs, Linux not yet — see [`docs/PLATFORMS.md`](docs/PLATFORMS.md) |
| `web_gui.py` | Web panel server (stdlib `ThreadingHTTPServer`, JSON API, watcher process controller, crash auto-restart, log) |
| `web/index.html` | Single-file production UI (embedded CSS/JS, CDN မလို) |
| `panel_core.py` | Web/Tk နှစ်ခုလုံး share လုပ်တဲ့ logic — `DEFAULTS`, `READ_PAUSED_STATUS`, `load_settings`/`save_settings`, `build_args`, `PanelState` |
| `radio_gui.py` | Tk panel "Subtitle Radio" (dark, resizable, screen-fit, always-on-top) + READ Checkbutton + Latest Subtitle ခလုတ် |
| `watch.py` | Watcher CLI — capture → OCR → tank → Speaker (synth + play threads), stdout protocol, `--start-paused`, stdin `read on`/`read off`/`reset`/`style X`/`color X`/`pick`, `ResetControl` (Latest Subtitle: tank + speaker ရှင်း၊ အသံရပ်), `StyleControl` (subtitle style live), `ColourControl` (subtitle colour live + eyedropper request) |
| `spoken_style.py` | Spoken-style Burmese for TTS — `သည်။` → `ပါတယ်။` / `တယ်။` (random 50/50), `ပါသည်။` → `ပါတယ်။`; all listening-style rules live here |
| `watcher_frame.py` | Overlay frame + **floating READ container** (AppKit/NSWindow, all Spaces, drag-inside-to-move, resize handles, hover fade, six-row pill: COLOUR row (left = Auto → White → Yellow preset cycle, GET = NSColorSampler eyedropper loupe), STYLE switch = Line \| Phrase, OCR switch = မြန်မာ \| English, READ click = read/pause, RECT switch = show/hide the rectangle, Latest Subtitle = old/misread text ရှင်း, drag = move) |
| `capture.py` | Screen capture (`mss`), `region.json` + `toggle.json` load/save (button position + RECT switch state), region selection helper |
| `region_picker.py` | တစ်ခါတည်း rectangle ရွေးတဲ့ overlay (`watch.py --select` / `capture.py --select`) |
| `ocr.py` | English OCR — Apple Vision framework (pyobjc) |
| `ocr_burmese.py` | မြန်မာ + English OCR — BurVision-Lite PP-OCRv6 (PaddleOCR) |
| `text_tank.py` | Text Tank — clean, dedupe, stability, queue cap, English punctuation rules, trusted lines, `clear()` + epoch (Latest Subtitle), subtitle styles `line` / `stream` + `set_style()` live switch (one tank, queue + repeat memory kept) |
| `translator.py` | VoxNexus-MT persistent CLI client (`eng_Latn` → `mya_Mymr`), 30 s timeout, restart retry |
| `tts_nara.py` | Nara Mini v1 ONNX TTS (`shoon`), English/Burmese g2p, number verbalization, ရပ်လို့ရတဲ့ playback (`stop_event`) |
| `demo.py` | Offline check: `tests/fixtures/subtitle_sample.png` → BurVision OCR → Nara TTS → `demo_speech.wav` |
| `scripts/setup.py` | One-click setup / first-run check (`--check`, `--verify`): Hugging Face download (gated model token မေး), engine build, Screen Recording check, self-test |
| `scripts/build_app.py` | Builds `dist/RMSV.app` (relocatable CPython + pruned site-packages + models + engine + licences, ad-hoc codesigned) and `dist/RMSV-<version>.dmg`; rebuilds stage into a fresh folder and move the old build to `build/old-<stamp>/` |
| `scripts/collect_licenses.py` | Regenerates `LICENSES/python-packages/` from the installed venv (licence files + `THIRD-PARTY.md`) |
| `assets/` | App icon (`icon_1024.png`, `icon_256.png`, `icon_128.png`) — used by the `.icns`, web favicon, About dialog |
| `LICENSES/` | Third-party licences shipped in the bundle/dmg: models (`models/`), Python, espeak-ng, and all bundled Python packages |
| `docs/` | `index.html` landing page (bilingual, GitHub Pages → https://kowinhtike.github.io/realtime-myanmar-subtitle-vision/), `shot-preview.jpg` project preview, `shot-panel.jpg` App UI, `shot-real*.jpg` real-usage screenshots (YouTube English, Telegram မြန်မာ, word-by-word auto-captions, creator captions) + `shot-panel/guide/about.jpg` app screenshots, `PLATFORMS.md` (cross-platform design + Windows porting checklist), `icon.png` |
| `tests/` | 375 stdlib unittest cases (models မလို — fake watcher/CLI/NSEvent/setup သုံးတယ်) |
| `requirements.txt` | Python dependencies (macOS Apple Silicon ပေါ် Python 3.13) |
| `LICENSE` | MIT license — project code အတွက်ပဲ (model တွေက သီးခြား license) |
| `CONTRIBUTING.md` · `CODE_OF_CONDUCT.md` · `SECURITY.md` | ပါဝင်နည်း · Contributor Covenant 2.1 · security ပြဿနာကို လျှို့ဝှက်စွာ တင်ပြနည်း |
| `.github/` | Issue template (bug / feature), PR template နဲ့ manual `tests` workflow (`workflow_dispatch`, macOS, Python 3.13) |
| `Start Subtitle Radio Web.command` | Finder double-click launcher (web panel + autostart) |
| `mysub` | Terminal launcher — `mysub` (start) · `mysub stop` · `mysub status` · `mysub setup` · `mysub check` · `mysub --help` (symlink into `~/.local/bin`) |
| `radio.json` · `region.json` · `toggle.json` | Run-time state — auto-created, gitignored |

---

## 🔧 Configuration

### `radio.json` (settings — panel က သိမ်းတယ်)

| Key | Default | တန်ဖိုး | အဓိပ္ပာယ် |
|---|---|---|---|
| `speed` | `1.4` | 0.5 – 3.0 | TTS အသံအမြန်နှုန်း |
| `fps` | `3` | 1 – 10 | OCR rate (တစ်စက္ကန့် ဘယ်နှခါ ဖတ်မလဲ) |
| `idle` | `true` | bool | စာတန်းမထွက် 10 s ကြာရင် OCR ကို 2 s တစ်ခါ နှေးမလား |
| `ocr` | `"burmese"` | `"burmese"` \| `"english"` | OCR engine |
| `translate` | `true` | အမြဲ `true` | READ AS မြန်မာ ပုံသေ — `false` ကို လျစ်လျူရှုတယ် |
| `style` | `"line"` | `"line"` \| `"stream"` | Subtitle style (live ပြောင်းလို့ရ; `"auto"` ဟောင်းက Line ကို ပြန်ကျ) |

### `region.json` (frame rectangle)

```json
{"region": [162, 602, 967, 153], "updated": "2026-12-24T14:28:06"}
```

`[x, y, w, h]` — screen pixels (Quartz top-left)။ Frame ကို ရွှေ့/resize လုပ်တိုင်း auto-save ဖြစ်တယ်။

### `toggle.json` (floating READ container: position + RECT switch)

```json
{"pos": [1318, -250], "rect": true, "updated": "2026-12-24T18:37:28"}
```

`[x, y]` — floating container ရဲ့ ဘယ်အပေါ်ထောင့်၊ screen pixels (Quartz top-left)။ ဆွဲရွှေ့တိုင်း auto-save ဖြစ်တယ်။
`"rect"` — RECT switch state (`true` = rectangle ပြတယ်၊ `false` = ပျောက်/click-through)။ မရှိရင် ပြတယ်လို့ မှတ်တယ်။
ဖိုင်မရှိရင် (သို့) သိမ်းထားတဲ့နေရာ မျက်နှာပြင်ပေါ် မရှိတော့ရင် frame ရှိတဲ့ monitor ရဲ့ ညာဘက်အောက် (အနား 24 px) မှာ ပေါ်တယ်။

---

## 🔌 Web API

Default: `http://127.0.0.1:8765` · POST body = JSON (`Content-Type: application/json`) · POST ရဲ့ `Origin` က
`Host` နဲ့ မကိုက်ရင် **403** (တခြား website ကနေ watcher ကို မမောင်းနိုင်အောင်)။

| Method | Path | ဘာလုပ်လဲ |
|---|---|---|
| `GET` | `/` | Web panel page |
| `GET` | `/api/state` | `{running, read, style, colour, status, tone, heard, translated, speak, hint, tank, settings, log, log_rev, region, uptime, server_time}` |
| `POST` | `/api/start` | Watcher စ — frame ချက်ချင်းပေါ်၊ READ OFF (ခေတ္တရပ်ထား) အနေနဲ့ |
| `POST` | `/api/stop` | Watcher ရပ် (transcript ရှင်း) |
| `POST` | `/api/toggle` | Running ဆိုရင် stop, မဟုတ်ရင် start (READ OFF) |
| `POST` | `/api/read` | `{"on": true\|false}` — READ on/off (watcher မရှိရင် 409, bool မဟုတ်ရင် 400) |
| `POST` | `/api/settings` | `{speed?, fps?, idle?, ocr?, style?, subtitle_color?, translate?}` patch — save + running ဆိုရင် sync restart (READ အခြေအနေ ဆက်ထိန်း)။ `style` နဲ့ `subtitle_color` (`auto` \| `white` \| `yellow` \| `#rrggbb`) ကတော့ **live** (stdin `style X` / `color X`) — restart မလုပ် |
| `POST` | `/api/color/pick` | Get colour — watcher ရဲ့ pill က eyedropper loupe ဖွင့်တယ် (watcher မရှိရင် 409); ရွေးလိုက်တဲ့အရောင်က `[color] subtitle colour #rrggbb` အနေနဲ့ ပြန်လာပြီး `radio.json` မှာ သိမ်းတယ် |

```bash
curl -s http://127.0.0.1:8765/api/state | python3 -m json.tool
curl -s -X POST http://127.0.0.1:8765/api/start
curl -s -X POST -H 'Content-Type: application/json' -d '{"on":true}' http://127.0.0.1:8765/api/read
curl -s -X POST -H 'Content-Type: application/json' -d '{"ocr":"english","fps":4}' http://127.0.0.1:8765/api/settings
curl -s -X POST http://127.0.0.1:8765/api/stop
```

- တန်ဖိုးမမှန်ရင် **400** `{"error": "…"}` (ဥပမာ `speed` 0.5–3.0 ပြင်ပ, `ocr` မမှန်)။
- `{"translate": false}` → **400** `{"error": "read-as is fixed to Burmese"}`။ `{"translate": true}` က no-op အနေနဲ့ လက်ခံတယ်။
- Port 8765 မရရင် 8765–8784 အတွင်း နောက် port ကို auto ရွေးတယ်။

---

## ⌨ CLI Reference

### `web_gui.py`

| Flag | Default | အဓိပ္ပာယ် |
|---|---|---|
| `--autostart` | off | Server နဲ့အတူ watcher ကို ချက်ချင်း စ |
| `--no-open` | off | Browser ကို မဖွင့်ပါနဲ့ |
| `--port N` | `8765` | Port |
| `--host H` | `127.0.0.1` | `0.0.0.0` = LAN/phone ကနေ ရောက်နိုင် |

### `radio_gui.py`

| Flag | အဓိပ္ပာယ် |
|---|---|
| `--autostart` | Panel ပွင့်ပြီးရင် watcher ကို စ |

### `watch.py` (panel က ဒါကို spawn လုပ်တယ်; တိုက်ရိုက်လည်း မောင်းနိုင်တယ်)

| Flag | Default | အဓိပ္ပာယ် |
|---|---|---|
| `--engine vision\|burmese` | `vision` | OCR engine |
| `--lang en-US` | – | Vision recognition language |
| `--translate` | off | English OCR → မြန်မာ (VoxNexus-MT) — `--speak` နဲ့ တွဲရမယ် |
| `--speak` | off | Nara Mini v1 နဲ့ ဖတ် |
| `--frame` | off | Overlay frame ပြ (drag/resize; `region.json` သိမ်း) |
| `--region X,Y,W,H` | – | Rectangle ကို ကိုယ်တိုင်သတ်မှတ် |
| `--select` | off | စတင်ချိန် rectangle ရွေး |
| `--display N` | auto | ဘယ် monitor မှာ frame ပြမလဲ (auto = mouse ရှိတဲ့ monitor) |
| `--interval S` | `1.0` | OCR အကြား စက္ကန့် (`1/fps`) |
| `--speed X` | `1.3` | TTS speed |
| `--style line\|stream` | `line` | Subtitle style: **line** = စာကြောင်းပြည့် subtitle (frame = subtitle တစ်ခု) · **stream** = Phrase mode (rolling auto-captions ကို စာကြောင်းစုပြီး ပုဒ်ဖြတ်နဲ့ ဆုံးမှ ဖတ် — `. ! ? …` · `။ ၊`)။ run နေစဉ် stdin `style X` / pill နဲ့ live ပြောင်းလို့ရ |
| `--subtitle-color auto\|white\|yellow\|#rrggbb` | `auto` | မြန်မာ OCR ရှာမယ့် စာသားအရောင်: **auto** = အဖြူ + အဝါ/ရွှေရောင် · **white** · **yellow** · **#rrggbb** (eyedropper နဲ့ ရွေးထား)။ run နေစဉ် stdin `color X` / `pick` / pill ရဲ့ COLOUR row နဲ့ live ပြောင်းလို့ရ |
| `--stable N` | `2` | Queue မတင်ခင် ဘယ်နှ frame တည်ငြိမ်ရမလဲ |
| `--idle-after S` / `--idle-interval S` | `10` / `2` | Idle mode (0 = ပိတ်) |
| `--start-paused` | off | Frame ပြပြီး ရပ်ထားမယ် — stdin က `read on` ရောက်မှ OCR စတယ် (panel တွေ သုံးတယ်) |
| `--start-delay S` | `0` | စပြီး ဘယ်နှစက္ကန့်နောက်မှ OCR စမလဲ (legacy — panel တွေ မသုံးတော့) |
| `--count N` | `0` | N frame ပြီးရင် ရပ် (0 = မရပ်ဘူး) |

အခြား: `capture.py --select` / `capture.py --region X,Y,W,H` (rectangle ရွေး/သတ်မှတ်) ·
`demo.py [--image path] [--no-speak]` (offline OCR → TTS check) ·
`scripts/setup.py [--check | --verify | --skip-verify] [--engine-tag TAG]` (one-click setup / first-run check)။

---

## 🔧 App ကို build လုပ်နည်း (Build the macOS app)

```bash
# models + engine အရင် setup လုပ်ထားရမယ် (mysub setup / scripts/setup.py)
.venv/bin/python scripts/build_app.py              # → dist/RMSV.app + dist/RMSV-1.0.0.dmg
.venv/bin/python scripts/build_app.py --app-only   # app ပဲ (dmg မလုပ်)
.venv/bin/python scripts/build_app.py --no-sign    # ad-hoc codesign မလုပ်
```

- **Bundle ထဲမှာ ပါတာ:** `Contents/Resources/{app,python,models,vendor,licenses}` — relocatable CPython 3.13
  (`--base-python`, default က `.venv` ရဲ့ base Python — `sys.base_prefix`; လိုရင် `RMSV_BASE_PYTHON` နဲ့ override လုပ်ပါ), `.venv` ထဲက pruned
  site-packages, models ၄ ခု (PaddleOCR docs/tests ဖယ်), `voxnexus-mt-cli`, licences, `icon.icns`။
- **Size:** app ~1.4 GB (models 593 MB + python ~780 MB) → dmg ~0.5–0.7 GB။ Build က ~5–8 မိနစ် (codesign + dmg compress ပါ)။
- **Codesign:** ad-hoc (`codesign --force --deep --sign -`) + `--verify --deep --strict`။ Apple Developer ID မရှိလို့
  notarize မလုပ်ထားဘူး — ပထမဆုံးဖွင့်ရင် Open Anyway / right-click → Open (အပေါ်က app section)။
- **Rebuild:** staging folder အသစ်ထဲ build ပြီး အောင်မြင်မှ `dist/` နဲ့ လဲတယ်; ဟောင်းတာကို `build/old-<stamp>/` ထဲ
  ရွှေ့ထားတယ် (auto မဖျက်ဘူး — လိုမရှိရင် `build/` ကို ကိုယ်တိုင်ဖျက်နိုင်တယ်)။
- **Licences အသစ် generate:** `.venv/bin/python scripts/collect_licenses.py` (package အသစ်ထည့်ပြီးရင်)
- **App ကို စမ်း run:** `open dist/RMSV.app` — data က `~/Library/Application Support/RMSV/` မှာ သိမ်းတယ် (dev checkout နဲ့
  မရောဘူး); log: `/tmp/frame.log`။

---

## 🧪 Tests

```bash
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests -v
# → Ran 375 tests ... OK   (model မလို၊ ~5 s)
```

- `test_setup.py` — first-run status detection (models, engine, build tools, Screen Recording allowed/denied/unknown), `--check` exit codes, Hugging Face download calls + gated error message + token sources, cmake configure command, engine output copy (symlinks + executable bit), rpath idempotence, cmake/ninja wheel fallback, GGUF checksum, full setup downloads only what is missing
- `test_text_tank.py` — tank flushing, duplicates, queue cap, English punctuation rules, trusted lines, `clear()` က queue + pending tail + repeat memory ရှင်းပြီး epoch တိုး
- `test_text_tank_styles.py` — subtitle styles: `line`/`stream` switch (default Line, `auto` က Line ကို ပြန်ကျ, queue + memory kept, pending dropped, `clear()` resets stream), **line** (whole frame = one block, 2 frames or sentence end, replaced/blank flush, low-score flash dropped, **screen memory**: static caption ကို ၃၀ စက္ကန့်အတွင်း တစ်ခါပဲဖတ်, OCR jitter variant ထပ်မဖတ်, blank တစ် frame glitch မရှင်း, blank ၂ frame ဆိုရင် ပြန်ဖတ်, flushed block ကို မှတ်ထား, `clear()` / style switch က မေ့, block အသစ်က အစားထိုး), **stream** (sentence collected until punctuation, several sentences in one window, scrolling accumulation, paused caption not repeated, blank flush, unrelated caption flushes pending first, stall timeout, growing phrase resets stall, max-wait cap, long-phrase cut, OCR misread corrected, switching to stream mid-sentence does not repeat)
- `test_watcher_frame.py` — frame drag-inside / handle resize / hover fade logic, RECT switch ပိတ်ရင် alpha 0 + hover/click မတုံ့ပြန်၊ ပြန်ဖွင့်ရင် bright ပြန်ဖြစ်ပြီး fade; floating READ container (အတန်း ၆ တန်း၊ 116×158): ထိပ်ဆုံး COLOUR row (ဘယ်ဘက် click = Auto → White → Yellow cycle, ညာဘက် GET = eyedropper callback, drag မှ trigger မဖြစ်, colour sync, `next_colour`, `_nscolor_to_hex`, pill `[color]` log + pick request → NSColorSampler (mock) + cancel), STYLE row (Line / Phrase — halves click, callback, drag မှ trigger မဖြစ်, active segment စိမ်း), OCR row (ဘယ်ဘက် မြန်မာ / ညာဘက် English click က engine ကို ရွေး၊ callback + drag မှ trigger မဖြစ်၊ active segment စိမ်း + စာလုံးအရောင်), READ click က READ ကိုပဲ toggle (drag မှ toggle မလုပ်), RECT click က rectangle ကိုပဲ toggle, Latest Subtitle click က callback ကိုပဲ ခေါ်, ဘယ်အတန်းကနေ drag လုပ်လုပ် ရွေ့ပြီး trigger မဖြစ်, jitter သေးသေးဆို click, gate + style sync, Esc ရပ်, ON/OFF + RECT + Latest Subtitle အရောင်, knob/LED နေရာ, bin icon, divider ၅ ခု, colour dot ၂ ခု + GET button, saved/default position, RECT state သိမ်း/ပြန်သုံး, `toggle.json` round-trip (fake NSEvent/NSCursor/NSColor/NSBezierPath)
- `test_gui_parse.py` — panel stdout parsing, `build_args` (`--start-paused`, `--style`), `[gate]` lines → READ state, `[ocr]` line → `_set_ocr`, `[style]` line → `_set_style` (live stdin, no restart), `[color]` line → `_set_colour` (live stdin `color X`, `pick`, no restart), `--subtitle-color`, `[my]` translated line, `[reset]` က transcript ရှင်း
- `test_tts_english.py` — English number verbalization
- `test_translator.py` — subprocess protocol, crash retry, timeout, missing files (fake CLI)
- `test_speaker.py` — tank keeps English, translate once per line, volatile output no repeats, fallback, 3-failure disable, spoken style applied before TTS, `_stdin_control` gate (`read off`/`read on`/`reset`/`style X`, last command wins, EOF keeps state), `StyleControl` (live tank switch, pending before attach, quiet pill switch), `ColourControl` (presets + `#rrggbb` normalise, unknown ignored, announce once, quiet switch, stdin `color X` / `pick`), `_grace_wait`, `Speaker.clear()` က ဖတ်နေတဲ့အသံ ရပ် + စောင့်နေတဲ့ WAV ဖျက်, ရှင်းချိန် synthesize လုပ်နေတဲ့ စာကြောင်း ဘယ်တော့မှ မဖတ်, `ResetControl` ready မဖြစ်ခင် နှိပ်ထားရင် pending + wake, ရှင်းပြီးနောက် စာကြောင်းအသစ် ပုံမှန်အလုပ်, READ gate (gate ပိတ်ထားရင် synthesis စောင့်, READ ပိတ်ရင် queue/playing အသံအားလုံးရပ်, `_set_read` on_pause က on→off ပြောင်းချိန်မှပဲ ခေါ်, stdin `read off` က စာဟောင်းရှင်း)
- `test_spoken_style.py` — `သည်။` → random `ပါတယ်။` / `တယ်။`, `ပါသည်။` never doubled, multi-sentence lines, other endings untouched
- `test_ocr_colour.py` — subtitle colour masks: `normalize_colour`/`is_colour` (auto · white · yellow · `#rgb`/`#rrggbb`, unknown → auto), synthetic white/yellow frames (auto reads both, white/yellow restrict, picked `#ffe600` vs `#ffffff` hue match), dark text on a white page, real fixtures (white 2 lines, pale-yellow `subtitle_yellow_sample.jpg` 1 line — white mode misses it, auto/yellow/picked find it)
- `test_paths.py` — dev vs bundled resolution, env overrides (`RMSV_DATA_DIR`, `RMSV_RESOURCE_ROOT`, `RMSV_LOG_DIR`), `app_data_dir` for darwin/win/linux, `data_file`/`settings_path`/`region_path`/`toggle_path`, `ensure_data_dir`
- `test_backends.py` — `platform_name`, `available()`, `BackendUnavailable`, macOS adapters (overlay/ocr/audio/permissions), `parent_gone`, Windows stubs, unknown platform
- `test_launcher.py` — single-instance lock, `instance.url`, port probing + fallback, `shutdown()` idempotence, `/api/quit` callback, headless subprocess single-instance + SIGTERM exit
- `test_build_app.py` — `Info.plist` keys, launcher shell script, `icon.icns` sizes, site-packages/base-python/PaddleOCR pruning, model + vendor copies, app file copy, READ ME FIRST text, `remove_tree`, size/hash helpers
- `test_web_gui.py` — controller lifecycle with a fake watcher, settings validation/persistence, sync restart, concurrent toggles (no orphan), READ toggle (start paused, `/api/read` on/off, restarts keep READ state), `/api/reset` (ရပ်ထားရင် 409၊ run နေရင် transcript ရှင်း), floating container OCR line → save + restart with the other engine (READ state kept, no restart loop), subtitle style saved + passed as `--style`, live switch without restart (`/api/settings {"style": …}`, pill `[style]` line saves without restart), style line in `PanelState`, subtitle colour saved + passed as `--subtitle-color`, live switch without restart (`/api/settings {"subtitle_color": …}`, pill `[color]` line saves without restart), `/api/color/pick` (409 when stopped, picked `#rrggbb` saved live), `[color]` line in `PanelState`, colour control markers in the page, HTTP API 200/400/403/404/409, README AS fixed, `[gate]`/`[ocr]` status lines, `PanelState` resets, top-bar tip button between Guide and Start listening (gold `btn-tea`, inline SVG cup/leaf icon with `stroke="currentColor"`, no emoji, external support link, support URL synced)

---

## 🩺 Troubleshooting

| ပြဿနာ | စစ်ရမယ့်အရာ / ဖြေရှင်းနည်း |
|---|---|
| Frame မပေါ်ဘူး / မရွှေ့နိုင်ဘူး | Rectangle အတွင်းပိုင်း နှိပ်ပြီး ဆွဲပါ (cursor က လက်ပုံဖြစ်လာတယ်); အရွယ်ပြောင်းရင် handle ဆွဲပါ။ လုံးဝ မမြင်ရဘဲ click တွေ ဖြတ်သွားနေရင် floating READ container အောက်က **RECT** switch ပိတ်ထားတာ — နှိပ်ပြီး ပြန်ဖွင့်ပါ (စိမ်း = ပြ)။ Monitor များစွာရှိရင် ဘယ် monitor မဆို ဆွဲရွှေ့လို့ရတယ်။ |
| Rectangle က video ပေါ် click တွေကို စားနေတယ် | Floating READ container အောက်က **RECT** switch ကို နှိပ်ပြီး rectangle ကို ဖျောက်ထားပါ (မီးခိုး = ပျောက်) — မမြင်ရဘဲ click-through ဖြစ်သွားမယ်၊ READ ဖတ်တာကတော့ ဆက်လုပ်နေတယ်။ |
| Start နှိပ်ပြီး ဘာမှမဖတ်ဘူး | Start က watcher ကို `PAUSED — READ is off` နဲ့ စတယ် — screen ပေါ်က **READ** ခလုတ်လေး (frame ရှိတဲ့ monitor ရဲ့ ညာဘက်အောက်၊ ရွှေဝါ = ရပ်၊ စိမ်း = ဖတ်) ကို နှိပ်ပါ၊ ဒါမှမဟုတ် web READ popup (သို့) `R` key ကို ဖွင့်ပါ။ Log ထဲမှာ `[gate] reading on` ရှိမရှိ စစ်ပါ။ |
| READ ခလုတ်လေး မမြင်ဘူး / မရွှေ့နိုင်ဘူး | Frame လိုပဲ float ဖြစ်နေတဲ့ pill — drag ဆွဲပြီး (cursor က လက်ပုံပြောင်း) monitor ဘယ်ခုမဆို ရွှေ့လို့ရ၊ နေရာကို `toggle.json` မှာ သိမ်းတယ်။ သိမ်းထားတဲ့နေရာ မျက်နှာပြင်ပေါ် မရှိတော့ရင် frame ရှိတဲ့ monitor ရဲ့ ညာဘက်အောက်ကို ပြန်ရောက်တယ်။ |
| Subtitle style ကို ပြောင်းချင်တယ် | Floating container ရဲ့ **Line \| Phrase** တန်း (သို့) panel ရဲ့ **Subtitle style** — run နေစဉ် live ပြောင်းတယ် (restart မလို၊ READ မပြောင်း၊ log `[style] subtitle style …`)။ ဗီဒီယိုမှာပါပြီးသား စာကြောင်းပြည့် subtitle ဆို **Line**၊ YouTube ရဲ့ စာတစ်လုံးချင်း/စကားစုတစ်ခုချင်း auto-caption ဆို **Phrase**။ |
| အဝါရောင်/ရွှေရောင် မြန်မာ subtitle တွေ ကျော်သွားတယ် | Floating container ရဲ့ ထိပ်ဆုံးတန်း **COLOUR** ရဲ့ ဘယ်ဘက်ကို နှိပ်ပြီး **Yellow** (သို့) **Auto** ထားပါ — ဒါမှမဟုတ် **GET** နှိပ်ပြီး screen ပေါ်က အဝါရောင် စာသားကို နှိပ်ရွေးပါ (panel ရဲ့ **Subtitle colour → Get colour** လည်း ရ)။ `radio.json` မှာ `"subtitle_color"` သိမ်းတယ်; log ထဲမှာ `[color] subtitle colour …`။ |
| OCR engine ကို အလျင်အမြန်ပြောင်းချင်တယ် | Floating container ရဲ့ **မြန်မာ \| English** တန်း (Line/Phrase အောက်) ကို နှိပ်ပါ (သို့) panel ရဲ့ OCR ENGINE — setting သိမ်းပြီး watcher က အခြား engine နဲ့ ချက်ချင်း restart ဖြစ်တယ် (READ state မပျက်)။ |
| Window ကူးရင်း စာအဟောင်း / မှားဖတ်တာ ဖတ်သွားတယ် | Floating container ရဲ့ အောက်ဆုံးက **Latest Subtitle** ကို နှိပ်ပါ (သို့) web/Tk ရဲ့ Latest Subtitle ခလုတ် (သို့) `C` key — queue ထဲက စာတွေ ဖျက်၊ ဖတ်နေတဲ့အသံ ရပ်၊ repeat memory ရှင်းပြီး နောက်စာတန်းကို အသစ်လို ဖတ်တယ် (log `[reset] old text cleared`)။ |
| OCR က panel စာသားတွေ ဖတ်နေတယ် | Frame ကို web page/panel ပေါ် မထားပါနဲ့ — video စာတန်းနေရာပေါ် ရွှေ့ပါ။ |
| စာတန်းဖတ်တာ မရဘူး / Screen မမြင်ဘူး | System Settings → Privacy & Security → **Screen Recording** မှာ Terminal/IDE ကို ခွင့်ပြုပြီး app ကို ပြန်စပါ။ |
| `translate: OFF (…)` | `vendor/voxnexus-mt/bin/voxnexus-mt-cli` (သို့) `models/voxnexus-mt/VoxNexus-MT-0.6B-Q4_0.gguf` မရှိ/မအလုပ်လုပ် — "AI models" section အတိုင်း ပြင်ပါ။ |
| မြန်မာ OCR error / model မတွေ့ | `models/burvision/` နဲ့ `models/PaddleOCR/` ရှိမရှိ စစ်ပါ; ဒါမှမဟုတ် OCR ENGINE = **English** ကို ခဏသုံးပါ။ |
| အသံမထွက်ဘူး | Log ထဲ `tts error:` / `audio error:` ရှိမရှိ ကြည့်ပါ; output device စစ်ပါ; `models/nara-mini-v1/onnx/shoon/` ရှိမရှိ စစ်ပါ။ |
| `WATCHER EXITED — restarting (n/3)…` | Watcher crash ဖြစ်တယ် — `/tmp/frame.log` နဲ့ panel log ကို ကြည့်ပါ။ 3 ကြိမ်ဆက်တိုက်ဆိုရင် `STOPPED` မှာ ရပ်တယ်။ |
| Port 8765 သုံးမရဘူး | Panel က 8765–8784 ကို auto စမ်းတယ်; ဒါမှမဟုတ် `--port 8800` ပေးပါ။ |
| Web panel မပွင့်ဘူး | Terminal မှာ print ဖြစ်တဲ့ URL ကို ကိုယ်တိုင်ဖွင့်ပါ; server run နေပြီးသားလား `curl -s http://127.0.0.1:8765/api/state` နဲ့ စစ်ပါ။ |
| Tk panel မပေါ်ဘူး | Panel ကို ပြန် restart လုပ်ပါ (`pkill -f radio_gui.py` → ပြန်မောင်း)။ |

Log ဖိုင်များ: `/tmp/frame.log` (watcher), `/tmp/web_gui.log` (web server), `/tmp/radio.log` (Tk panel)။

---

## 🔒 Privacy & Security

- **အားလုံး local** — capture, OCR, translation, TTS အားလုံး သင့် Mac ပေါ်မှာပဲ run တယ်။ Runtime မှာ ဘယ်မှ data မပို့ဘူး။
- Web panel က default အနေနဲ့ `127.0.0.1` (သင့် Mac ထဲကပဲ ရောက်တယ်)။
- `--host 0.0.0.0` ပေးရင် LAN ပေါ်က device တွေ panel ကို ရောက်နိုင်တယ် — **login မရှိ**၊ ယုံကြည်ရတဲ့ Wi-Fi မှာပဲ သုံးပါ။
- POST requests တွေမှာ `Origin` == `Host` ကို စစ်တယ် (403) — တခြား website က သင့် watcher ကို မောင်းနိုင်မယ့် CSRF ကို ကာကွယ်တယ်။
- Security ပြဿနာ တွေ့ရင် public issue မဖွင့်ဘဲ လျှို့ဝှက်စွာ တင်ပြပါ — [SECURITY.md](SECURITY.md) ကို ကြည့်ပါ။

---

## 🗺 ကန့်သတ်ချက်များနဲ့ Roadmap

**လက်ရှိ ကန့်သတ်ချက်**

- macOS Apple Silicon ပေါ်မှာပဲ စမ်းထားတယ် (Windows/Linux အတွက် foundation ချထားပြီး — `backends/`, `docs/PLATFORMS.md` checklist)။
- English OCR စာသားကို **မြန်မာအသံ** နဲ့ပဲ ဖတ်တယ် — READ AS ကို မြန်မာ ပုံသေထားတယ်၊ GUI မှာ control မရှိ။
- OCR engine ကို ကိုယ်တိုင်ရွေးရတယ် — auto-detect မရှိဘူး (တမင် မထည့်ထားပါ)။
- Voice က `shoon` ပဲ (Nara Mini v1 မှာ voice ၄ မျိုးရှိပေမယ့် UI မှာ မရွေးရသေး)။
- BurVision-Lite က **CC-BY-NC-SA-4.0 (non-commercial)**; VoxNexus-MT က community license — commercial သုံးချင်ရင်
  သက်ဆိုင်ရာ license သတ်မှတ်ချက်တွေ လိုက်နာရမယ် (အောက်က License section)။
- Subtitle history/export, auto-update (Sparkle), Apple notarization (Developer ID လို) တို့ မပါသေး။

**ဖြစ်နိုင်တဲ့ နောက်ထပ် အဆင့်များ**

- [x] UI/launcher ကို project အမည် (RMSV) နဲ့ အပြည့်အဝ ညှိခြင်း (panel brand, About, icon, onboarding)
- [ ] Voice ရွေးစရာ (Nara Mini v1 voice ၄ မျိုး) / speed preset များ
- [ ] အခြား ဘာသာစကား / ဘာသာပြန် direction များ
- [ ] Subtitle transcript သိမ်း/export (SRT/TXT)
- [x] `.app` + `.dmg` packaging (`scripts/build_app.py`), WKWebView app window, licences bundle
- [ ] Windows build (`docs/PLATFORMS.md` checklist) / launchd auto-start
- [ ] Screenshot/GIF များ README ထဲ ထည့်ခြင်း

---

## 🤝 Contributing

- Issue / PR ကြိုဆိုပါတယ် — မြန်မာ သို့မဟုတ် English နဲ့ ရေးနိုင်ပါတယ်။ အတိုချုပ် လမ်းညွှန်က [CONTRIBUTING.md](CONTRIBUTING.md)၊
  ပါဝင်သူအားလုံး [Code of Conduct](CODE_OF_CONDUCT.md) ကို လိုက်နာရပါမယ်။
- ပြင်ဆင်တဲ့အခါ `-W error::ResourceWarning -m unittest discover -s tests` ကို အရင် run ပါ။ GitHub Actions သုံးချင်ရင်
  `.github/workflows/tests.yml` (manual `workflow_dispatch`) က အဲဒီ command ကိုပဲ macOS ပေါ်မှာ run တယ်။
- **မပြင်သင့်တဲ့ design ဆုံးဖြတ်ချက်များ** (bug fix မဟုတ်ရင် မပြောင်းပါနဲ့):
  - Translation ကို Text Tank **နောက်ပိုင်း** (TTS မတင်ခင်) မှာပဲ လုပ်ရမယ် — tank ရှေ့မှာလုပ်ရင် ထပ်ခါထပ်ခါ ဖတ်တတ်တယ်။
  - READ AS control / `--engine auto` ကို ပြန်မထည့်ရ။
  - Start နှိပ်ရင် watcher ကို **READ OFF** နဲ့ စရမယ် (frame + floating READ container ချက်ချင်းပေါ်၊ OCR မလုပ်) — screen ပေါ်က READ
    အတန်း (သို့) web popup/R key (သို့) `/api/read` ကို ဖွင့်မှ ဖတ်ရမယ်။ 10 စက္ကန့် countdown ကို ပြန်မထည့်ရ။
  - Floating container ရဲ့ ထိပ်ဆုံး **OCR row (မြန်မာ | English)** ကို မဖျက်ရ။ Click ရင် `[ocr] engine english` / `[ocr] engine
    burmese` line print ပြီး panel က setting သိမ်း + watcher ကို အခြား engine နဲ့ restart လုပ်ရမယ် (READ state ဆက်ထိန်း)။
  - Floating container ရဲ့ **RECT** အတန်း (rectangle show/hide) ကို မဖျက်ရ။ ပိတ်ထားချိန် alpha 0 + interior
    fill မဆွဲ + mouse event မခံ (`setIgnoresMouseEvents_`) ဖြစ်ရမယ် — click တွေ video ဆီ ဖြတ်သွားရမယ်။
  - Floating container ရဲ့ အောက်ဆုံး **Latest Subtitle** အတန်း (စာအဟောင်း / မှားဖတ်ထားတာ ရှင်းလင်း) ကို မဖျက်ရ။ Tank
    (queue, pending tail, repeat memory, transcript) နဲ့ speaker (စောင့်နေတဲ့ WAV + tank epoch/`stop_event` နဲ့ ဖတ်နေတဲ့
    အသံရပ်) ကို ရှင်းပြီး `[reset]` စာကြောင်း တစ်ကြောင်း print ရမယ်၊ `run_loop` ရဲ့ idle timing ကိုပါ reset လုပ်ရမယ်။
    READ gate နဲ့ rectangle မြင်နိုင်မှုကို မပြောင်းရ။
  - Overlay frame အတွင်းပိုင်းက 6/255 tint ကို ချန်ထားရမယ် — အဲဒါက rectangle ကို mouse လက်ခံပြီး drag ရွှေ့လို့ရစေတာပါ။
    ပျောက်နေချိန် (alpha 0) မှာတော့ fill ကို ချန်ပြီး click တွေ video ဆီ ဖြတ်သွားစေရမယ်။

---

## ☕ ကော်ဖီတိုက်ရန် (Support)

RMSV က **အခမဲ့နဲ့ ပြည့်စုံ**ပါတယ်။ ကြိုက်တယ်ဆိုရင် စေတနာအလျောက် ကော်ဖီတစ်ခွက် တိုက်နိုင်ပါတယ် —
👉 **[https://donate-win.netlify.app/](https://donate-win.netlify.app/)** (KBZPay · Aya Pay · WavePay · MMQR)

- **Optional tip သက်သက်ပါ** — feature ဘာမှ မဖွင့်ပေးဘူး၊ ads မရှိဘူး၊ app က လှူခြင်း/မလှူခြင်းနဲ့ မဆိုင်ဘဲ ပြည့်စုံနေတယ်။
- **Licence:** လှူဒါန်းခြင်းက bundled AI models (BurVision CC BY-NC-SA 4.0 · VoxNexus-MT Community License · Nara Apache-2.0)
  တွေရဲ့ **commercial licence ကို မပေးပါ** — commercial use အတွက် သက်ဆိုင်ရာ model author ကို မေးရပါမယ်။
- App ထဲမှာ: **About → ☕ Buy me a coffee** နဲ့ footer က **☕ ကော်ဖီတိုက်ရန်** link (default browser နဲ့ ပွင့်တယ်)။
- **Developer — Ko Win Htike:** [GitHub](https://github.com/kowinhtike) · [TikTok](https://www.tiktok.com/@itbywinhtikeofficial) · [YouTube](https://www.youtube.com/@itbywinhtikeofficial) · [Facebook](https://www.facebook.com/share/19mqnRka3D/) · [Telegram](https://t.me/winailab)

---

## 📜 License & Credits

### Project code

**MIT** — [LICENSE](LICENSE) ကို ကြည့်ပါ။ Copyright © 2026 **Ko Win Htike** (kowinhtike)။ Copyright notice နဲ့ permission notice ကို
ထိန်းသိမ်းထားသရွေ့ code ကို လွတ်လပ်စွာ သုံးနိုင်၊ ပြင်ဆင်၊ ဖြန့်ဝေနိုင်ပါတယ်။

> **အတိုင်းအတာ (Scope).** MIT license က ဒီ repo ထဲက code (Python ဖိုင်များ၊ `web/index.html`၊ launcher များ၊ test များနဲ့
> docs) ကိုပဲ ချုပ်တည်းပါတယ်။ AI model များနဲ့ translator engine ကို ပြန်လည် license ပေးတာ မဟုတ်ပါ — အဲဒါတွေကို သီးခြား
> download/build လုပ်ရပြီး အောက်က သူတို့ရဲ့ license အတိုင်း ရှိနေပါတယ်။ အထူးသဖြင့် **BurVision-Lite က CC-BY-NC-SA-4.0
> (non-commercial)** ဖြစ်တာကြောင့် မြန်မာ OCR model နဲ့ run တဲ့ RMSV ကို စီးပွားရေးအတွက် မသုံးရပါ၊ VoxNexus-MT သုံးတဲ့ product တွေမှာ
> **"Powered by VoxNexus"** ကို ဖော်ပြရပါမယ်။

**Bundle ထဲမှာ ပါတဲ့ licences:** app/dmg နဲ့ အတူ [`LICENSES/`](LICENSES/README.md) (`RMSV.app/Contents/Resources/licenses/`)
ကို ထည့်ပေးထားတယ် — models (`LICENSES/models/`), Python, espeak-ng notice, နဲ့ bundled Python packages ၇၃ ခုရဲ့
licence ဖိုင်များ (`LICENSES/python-packages/` + `THIRD-PARTY.md`)။ App ထဲက **About** မှာလည်း အတိုချုပ် ပြထားတယ်။

### Third-party models & engines (သီးခြား license တွေ)

| အရာ | License | အဓိက သတ်မှတ်ချက် |
|---|---|---|
| **BurVision-Lite PP-OCRv6 v0.1** (htoomyattun) | CC-BY-NC-SA-4.0 | **Non-commercial** ပဲ; derivative ကိုလည်း CC-BY-NC-SA-4.0 နဲ့ပဲ ဖြန့်ရမယ် |
| **VoxNexus-MT-0.6B** (CYBERNEXUS) | VoxNexus MT Community License 1.0 + Gemma Terms of Use | Personal/eval/non-commercial free; commercial ≤ USD 1M revenue ဆိုရင် registration လိုတယ်; product မှာ **"Powered by VoxNexus"** ဖော်ပြရမယ်; > $1M ဆိုရင် Enterprise License |
| **Nara Mini v1** (YeeNyunn) | Apache-2.0 | Redistribute လုပ်ရင် attribution + NOTICE ထည့်ရမယ် (Kokoro — hexgrad; VoxCPM2 — OpenBMB; Nara contributors / naraaudio.app) |
| **PaddleOCR** | Apache-2.0 | Code သုံးတဲ့အခါ license/NOTICE ထိန်းသိမ်းရမယ် |
| **voxnexus-mt.cpp** (voxnexus-mt.cpp, llama.cpp/ggml အခြေခံ) | MIT | Copyright notice ထိန်းသိမ်းရမယ် |
| **Apple Vision framework** | macOS system framework | Apple ရဲ့ OS terms အတိုင်း |

- ဒီ project က Apple, VoxNexus, Nara Audio, htoomyattun သို့ PaddlePaddle တို့နဲ့ တရားဝင် ဆက်စပ်မှု မရှိပါ။
- Commercial use စီစဉ်ရင် အထက်ပါ model license တွေကို အရင်စစ်ပါ (ဒါက legal advice မဟုတ်ပါ)။

### Credits

- **VoxNexus-MT** — [voxnexusai/VoxNexus-MT-0.6B-GGUF](https://huggingface.co/voxnexusai/VoxNexus-MT-0.6B-GGUF) · [voxnexus-mt.cpp](https://github.com/VoxNexusAI/voxnexus-mt.cpp)
- **Nara Mini v1** — [YeeNyunn/nara-mini-v1](https://huggingface.co/YeeNyunn/nara-mini-v1) · [naraaudio.app](https://naraaudio.app) (Kokoro · VoxCPM2)
- **BurVision-Lite** — [htoomyattun/BurVision-Lite-PPOCRv6-v0.1](https://huggingface.co/htoomyattun/BurVision-Lite-PPOCRv6-v0.1) · PaddleOCR
- Libraries: `mss`, `pyobjc`, `onnxruntime`, `paddlepaddle`, `numpy`, `num2words`, `phonemizer-fork`, `espeakng-loader`, `misaki`, `opencv-python-headless`, `pillow`, `pyclipper`, `shapely`, `scikit-image`, `pyyaml`
- Sibling project: [myanmar-live-translator](https://github.com/kowinhtike/myanmar-live-translator) — realtime English ⇄ Burmese speech translation

---

**Realtime Myanmar Subtitle Vision** · မျက်နှာပြင်ပေါ်က စာတန်းတွေကို မြန်မာအသံနဲ့ ဖတ်ပေးတဲ့ macOS app
