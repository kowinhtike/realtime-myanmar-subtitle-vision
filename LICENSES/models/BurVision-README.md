---
license: cc-by-nc-sa-4.0
language:
  - my
  - en
tags:
  - ocr
  - paddleocr
  - pp-ocrv6
  - paddlepaddle
  - burmese
  - myanmar
  - burvision
  - mobile-ocr
pipeline_tag: image-to-text
library_name: paddleocr
datasets:
  - pndaza/burmese-ocr-1m
  - pndaza/burmese-ocr-5m
  - alexbeatson/burmese_ocr_data
---

# BurVision-Lite PP-OCRv6 v0.1 (`BurVision-Lite-PPOCRv6-v0.1`)

**BurVision-Lite PP-OCRv6 v0.1** is a fast, lightweight **Burmese (Myanmar) + English** text-line recognition model built on **PaddleOCR (PP-OCRv6 small)** (268-character Unicode Burmese + English dictionary), designed to pair with PaddleOCR's 4.9 MB mobile text detector (`PP-OCRv5_mobile_det`) for full-page Burmese book OCR and mobile/edge deployment.

![BurVision-Lite demo: detected lines on a Burmese book page beside the extracted text.](demo_internet_archive.png)

The page image is from the Internet Archive: [Books in Burmese](https://archive.org/details/booksinburmese/LayKyunYanAungPhaung-daw-ooPagodayeKyiYeNaukPhayarGyiThamaingAkyinAshinTheravamsa/page/n1/mode/2up).


---

## Evaluation Benchmarks

Evaluated on fixed public Hugging Face test/holdout splits. None of these test lines were included in training.

| Evaluation Dataset | Split / Subset | CER | SER | Notes |
|---|---|---|---|---|
| [`pndaza/burmese-ocr-1m`](https://huggingface.co/datasets/pndaza/burmese-ocr-1m) | `test` split (2,000 lines) | **0.3050%** | **0.7499%** | 407 char edits / 133,430 chars; 404 syllable edits / 53,871 syllables |
| [`pndaza/burmese-ocr-1m`](https://huggingface.co/datasets/pndaza/burmese-ocr-1m) | Stacked-character subset (1,593 lines with `U+1039`) | **0.3504%** *(no-space)* | **0.8944%** | 30 virama (`U+1039`) deletions across 1,593 lines |
| [`alexbeatson/burmese_ocr_data`](https://huggingface.co/datasets/alexbeatson/burmese_ocr_data) | Real-document holdout (1,000 lines) | **0.8272%** | **1.4439%** | Real PDF/document line crops (312 syllable edits / 21,608 syllables) |

SER is the corpus-level Syllable Error Rate, computed with standard Myanmar Unicode syllable segmentation (Ye Kyaw Thu `sylbreak` rules, keeping stacked `U+1039` clusters intact and treating spaces as word separators).

---

## Tested Settings for Real Documents

Real Burmese books — especially tight vintage print and 2-page spreads — need careful detection and reading-order settings so upper/lower Burmese diacritics (`ိ ီ ံ ္`) are not clipped, double-height boxes are split cleanly, spine staple holes are ignored, and 2-page spreads read **Left page → Right page** in order.

Tested settings for real documents (implemented in [`infer_page.py`](./infer_page.py)):

- **Detector:** `PP-OCRv5_mobile_det` (4.9 MB)
- **Detection flags:** `det_db_thresh=0.33`, `det_db_box_thresh=0.55`, `det_db_unclip_ratio=1.25`
- **Crop padding:** `pad_y_ratio=0.03`, `pad_x_px=5`
- **Post-processing:**
  - Containment deduplication (`0.70`) to drop overlapping sliver boxes
  - Spine-gutter & vertical-blob noise filter (drops binding tears/staple holes while preserving top/outer page numbers)
  - Tall-box auto-split (`1.55×` median line height at horizontal white valleys `< 0.32×` peak ink density)
  - Recursive **X-Y cut** reading order with inset column-gutter detection (tested on single-column pages, 2-page book spreads, and 2-column magazine layouts)
  - Recognizer confidence filter (`min_rec_conf=0.60`)

---

## Quickstart

```bash
# 1. Install PaddlePaddle 3.2.0 and PaddleOCR
pip install paddlepaddle-gpu==3.2.0 opencv-python-headless pillow pyyaml
git clone https://github.com/PaddlePaddle/PaddleOCR.git
cd PaddleOCR && git checkout dab3fe35379033fdcb2d0e9572fac0b36c9a9ebf
pip install -r requirements.txt

# 2. Run full-page Burmese OCR with the tested settings for real documents
python infer_page.py \
  --image book_page.jpg \
  --paddleocr_dir ./PaddleOCR \
  --det_model_dir ./PP-OCRv5_mobile_det_infer \
  --rec_config ./v6small_w1280.yml \
  --rec_ckpt ./best_accuracy \
  --dict_path ./my_dict_v1_268.txt \
  --out_dir ./out
```

---

## Model & Training Summary

- **Base framework & architecture:** [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) **PP-OCRv6 small** line recognizer (CTC decoding)
- **Dictionary:** `my_dict_v1_268.txt` (268 tokens covering full Unicode Burmese, stacked virama `U+1039`, Myanmar digits/punctuation, and English ASCII)
- **Training data (610,828 lines, strictly deduplicated against all evaluation splits):**
  - [`pndaza/burmese-ocr-1m`](https://huggingface.co/datasets/pndaza/burmese-ocr-1m) (`train` split)
  - [`pndaza/burmese-ocr-5m`](https://huggingface.co/datasets/pndaza/burmese-ocr-5m) (37-font Burmese + dense/stacked subset)
  - [`alexbeatson/burmese_ocr_data`](https://huggingface.co/datasets/alexbeatson/burmese_ocr_data) (real document lines outside the 1,000-line holdout)

---

## Known Limitations

- Very dense, low-resolution, or heavily skewed scans can still drop occasional characters on long lines.
- Highly decorative display fonts and handwritten text are out of scope for v0.1.
- On multi-column pages with extremely narrow column gutters, `PP-OCRv5_mobile_det` can occasionally bridge adjacent lines across columns; pairing with a layout detector (such as `PP-DocLayout-S`) before line detection avoids this.

---

## License & Acknowledgments

- **Base framework:** [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) (Apache-2.0)
- **Open Burmese datasets:** [`pndaza/burmese-ocr-1m`](https://huggingface.co/datasets/pndaza/burmese-ocr-1m), [`pndaza/burmese-ocr-5m`](https://huggingface.co/datasets/pndaza/burmese-ocr-5m), and [`alexbeatson/burmese_ocr_data`](https://huggingface.co/datasets/alexbeatson/burmese_ocr_data)
- **License:** [CC-BY-NC-SA-4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) — free for research, education, and community collaboration to improve Burmese OCR and low-resource Burmese datasets. Non-commercial use only; derivatives must remain under CC-BY-NC-SA-4.0 (contact the author for commercial licensing).
- **Credit:** This model is free for non-commercial use. If you use it in a project or product, please credit the author, Htoo Myat Tun (htoomyattun), and cite BurVision-Lite PP-OCRv6 v0.1.
