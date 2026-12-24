## What changed

<!-- One or two sentences: what does this PR do and why? -->

## Type

- [ ] Bug fix
- [ ] New feature / improvement
- [ ] Docs only
- [ ] Tests only

## How was it tested?

<!-- Paste the test result line, e.g. `Ran 130 tests in 4.1s — OK` -->

```bash
.venv/bin/python -W error::ResourceWarning -m unittest discover -s tests
```

Manual check (if UI/overlay changed):

- [ ] Web panel
- [ ] Tk panel
- [ ] Floating READ container (READ / RECT / Latest Subtitle)
- [ ] Overlay frame (drag / resize / hidden)

## Checklist

- [ ] Tests pass locally (with `-W error::ResourceWarning`).
- [ ] README updated in **both** Burmese (`README.md`) and English (`README.en.md`) if behaviour, flags, the API,
      the file layout or the test count changed.
- [ ] Design rules kept (see *Contributing*): translate after the Text Tank, Burmese voice only, READ gate starts
      paused, RECT and Latest Subtitle rows intact, 6/255 frame tint.
- [ ] No models, `vendor/`, `.venv/`, `radio.json`, `region.json`, `toggle.json` or logs committed.
