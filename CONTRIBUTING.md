# Contributing to Realtime Myanmar Subtitle Vision (RMSV)

Thanks for taking the time to help! Issues and pull requests are welcome — in **Burmese or English**.

## Ways to help

- Report a bug with the **Bug report** issue template (include the panel status and the last lines of the log).
- Suggest a feature with the **Feature request** template.
- Improve the Burmese or English README, fix typos, add a screenshot/GIF.
- Send a PR for an item in the *Limitations & roadmap* section of the README.

## Development setup

```bash
git clone https://github.com/kowinhtike/realtime-myanmar-subtitle-vision.git
cd realtime-myanmar-subtitle-vision
python3.13 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

- **Tests need no models** (no `models/`, no `vendor/`): the suite uses fake watchers, fake translator CLIs and
  fake `NSEvent`s. Run it before every change:

  ```bash
  .venv/bin/python -W error::ResourceWarning -m unittest discover -s tests
  ```

  Expected: `Ran 174 tests ... OK` in a few seconds. A manual GitHub Actions workflow
  (`.github/workflows/tests.yml`, Actions tab → *tests* → *Run workflow*) runs the same command on macOS.
- Running the app itself (OCR, translation, TTS) needs the model files and the built translator engine. One
  command installs both: `.venv/bin/python scripts/setup.py` (or `mysub setup`) — it downloads the models (asking
  for a Hugging Face token for the gated VoxNexus-MT), builds the translator engine, checks Screen Recording and
  runs a self-test; `--check` only reports. See *AI models & engines* in the [README](README.md) /
  [README.en.md](README.en.md) for the manual steps.

## Design rules to keep

The pipeline is deliberate. Please read *Contributing* in the README for the full list; the short version:

1. **Capture → OCR → Text Tank → translate ONCE (right before TTS) → spoken style → TTS.** Never translate
   before the tank — it causes repeated speech.
2. **Voice is always Burmese.** Do not add a READ AS control, do not re-add `--engine auto`.
3. **Start launches the watcher with READ OFF** (`--start-paused`). Reading starts only from the floating READ
   row, the web popup, the `R` key or `POST /api/read`. Do not re-add a countdown.
4. **The floating container keeps its four rows**: OCR engine switch (မြန်မာ | English — prints `[ocr] engine …`;
   the panel saves it and restarts the watcher), READ (read/pause), RECT (show/hide the rectangle, click-through
   when hidden) and Latest Subtitle (clear old / misread text — tank + speaker + playback).
5. **Overlay frame**: drag inside the rectangle to move, handles to resize, 6/255 interior tint (it is what lets
   the rectangle accept the mouse), no fill while hidden.
6. The web panel is **local-only by default** (`127.0.0.1`) and **stdlib only** — no web framework, no CDN.

If a change needs to break one of these rules, open an issue first so we can talk about it.

## Code style

- Python 3.13, standard library first; keep the existing style (4 spaces, `from __future__ import annotations`,
  type hints on public functions, docstrings that explain *why*).
- Comments and UI text may be Burmese or English — match the file you are editing.
- No new runtime dependency without a good reason; if you add one, update `requirements.txt` and the README.

## Pull requests

- One topic per PR; keep diffs small and focused.
- Update **both** `README.md` (Burmese) and `README.en.md` (English) when you change behaviour, flags, the API or
  the file layout. Test counts appear in several places — update them all.
- Run the tests and paste the result in the PR description (the PR template asks for it).
- By submitting a PR you agree that your contribution is licensed under the project's MIT license
  (see [LICENSE](LICENSE)).

## Reporting security issues

Please do **not** open a public issue for security problems — follow [SECURITY.md](SECURITY.md).

## Community

Everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
