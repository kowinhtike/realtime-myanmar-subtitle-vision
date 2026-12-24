# Security Policy

## Supported versions

Only the latest commit on `main` is supported. This is a local desktop tool — there are no released binaries.

## Reporting a vulnerability

Please **do not** open a public issue for a security problem.

- Preferred: use GitHub's private vulnerability reporting — go to the **Security** tab of this repository →
  **Report a vulnerability** (this opens a private advisory only the maintainer can see).
- Or email **iamwinhtike@gmail.com** with `RMSV security` in the subject.

Please include:

- what the problem is and how it can be triggered (steps or a small proof of concept);
- the macOS version and the commit (`git log -1 --oneline`) you tested;
- how you started the app (web panel, Tk panel, `watch.py` directly) and whether `--host 0.0.0.0` was used.

This is a volunteer project — reports are handled on a best-effort basis. Please give the maintainer a reasonable
window to fix the issue before publishing details.

## Scope

RMSV runs entirely on your Mac: screen capture, OCR, translation and TTS all stay local. What matters for security:

- **Web panel**: binds to `127.0.0.1` by default (local only). `--host 0.0.0.0` exposes the panel to the LAN with
  **no authentication** — this is documented behaviour, not a vulnerability. POST requests are checked for
  `Origin` == `Host` (else 403) to block CSRF from other websites. Anything that lets a **remote** or **other
  website** control the watcher, read the transcript, or escape that Origin check is in scope.
- **Watcher stdin protocol** (`read on/off`, `reset`) is internal to the panels; it is not a network surface.
- **Local files**: `radio.json`, `region.json`, `toggle.json`, `models/`, `vendor/` are never sent anywhere.

Out of scope:

- Running with `--host 0.0.0.0` on an untrusted network, or with a port forwarded to the internet.
- The fact that the app reads the screen area you selected and speaks it aloud (that is the product).
- Licence questions about the third-party models — see *License & credits* in the README.
- Vulnerabilities in third-party models or libraries (report those upstream; tell us if RMSV needs to pin or
  change something).

## What not to include

Reports, logs and screenshots must not contain private screen content, subtitles you captured, or personal data.
There are no API keys or accounts in this project.
