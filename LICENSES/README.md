# Licences — RMSV (Realtime Myanmar Subtitle Vision)

RMSV itself is free software under the **MIT License** (`RMSV-LICENSE.txt`).

The macOS app bundles third-party AI models and Python packages. They keep their own
licences; the full texts are in this folder (and inside `RMSV.app/Contents/Resources/licenses`).

## AI models

| Model | Used for | Licence | Files |
|---|---|---|---|
| **BurVision-Lite PP-OCRv6 v0.1** (`htoomyattun/BurVision-Lite-PPOCRv6-v0.1`) | Burmese OCR | **CC BY-NC-SA 4.0** — attribution, **non-commercial**, share-alike | `models/BurVision-LICENSE.txt`, `models/BurVision-README.md` |
| **VoxNexus-MT-0.6B** (`voxnexusai/VoxNexus-MT-0.6B-GGUF`) | English → Burmese translation | **VoxNexus MT Community License 1.0** + **Gemma Terms of Use** | `models/VoxNexus-MT-LICENSE.txt`, `models/VoxNexus-MT-NOTICE.txt`, `models/VoxNexus-MT-GEMMA_TERMS.txt` |
| **Nara Mini v1** (`YeeNyunn/nara-mini-v1`, shoon voice) | Burmese text-to-speech | **Apache-2.0** | `models/Nara-Mini-v1-LICENSE.txt`, `models/Nara-Mini-v1-NOTICE.txt` |
| **PaddleOCR** source (`PaddlePaddle/PaddleOCR`) | BurVision model code (`ppocr`) | **Apache-2.0** | `models/PaddleOCR-LICENSE.txt` |
| **voxnexus-mt-cli** (`VoxNexusAI/voxnexus-mt.cpp`, v0.1.3) | runs the VoxNexus GGUF | see the VoxNexus project / model licence | — |

### What this means for you

* **RMSV is free** to download and use. The bundled BurVision OCR model is
  **non-commercial** (CC BY-NC-SA 4.0): if you want to use RMSV commercially, contact the
  BurVision author for a commercial licence of the model (or use the English OCR engine,
  which is Apple Vision and not covered by BurVision).
* **VoxNexus-MT** (translation): free commercial use is limited to organisations with
  annual revenue ≤ USD 1,000,000 and requires registration at
  <https://voxnexus.ai/community-license/register> before first use; larger organisations
  need an Enterprise License (partner@voxnexus.ai). Products that make commercial use of
  VoxNexus-MT must display **“Powered by VoxNexus”** (the RMSV About panel does).
* **Attribution**: BurVision-Lite by htoomyattun · VoxNexus-MT by CYBERNEXUS TECHNOLOGY
  PTE. LTD. (derived from T5Gemma 2 / Gemma) · Nara Mini v1 by YeeNyunn (adapted from
  Kokoro and VoxCPM2) · PaddleOCR by PaddlePaddle.

## Python

* **Python 3.13** — PSF License (`python/PYTHON-LICENSE.txt`)
* **espeak-ng 1.52** (via `espeakng-loader`) — GPL-3.0-or-later (`python/espeak-ng-NOTICE.txt`)
* **Python packages** — `python-packages/THIRD-PARTY.md` lists every bundled package,
  version, licence and source; the licence texts are next to it.

> Note: some bundled packages are copyleft (GPL-3.0-or-later: phonemizer-fork, espeak-ng;
> LGPL: num2words; MPL-2.0: certifi, tqdm). They are shipped unmodified; their licence
> texts and source links are included here.
