#!/usr/bin/env python3
"""Where RMSV keeps its files — works the same from the git checkout and from RMSV.app.

Dev checkout (project root):          models/, vendor/, web/ and the user files
                                       (radio.json, region.json, toggle.json) all sit next to the .py files.
macOS app bundle (RMSV.app):          Resources/app/      the .py files + web/
                                       Resources/models/   AI models
                                       Resources/vendor/   voxnexus-mt-cli
                                       ~/Library/Application Support/RMSV/   radio.json, region.json, toggle.json

Resolution order for every path (first wins):
  1. environment override: RMSV_DATA_DIR, RMSV_RESOURCE_ROOT, RMSV_LOG_DIR, RMSV_BUNDLED
  2. bundle layout (RMSV.app/Contents/Resources/{app,models,vendor} + Contents/Info.plist)
  3. the git checkout (everything under the project root)

Windows mapping (used when the app is built for Windows, see docs/PLATFORMS.md):
  data dir  ->  %APPDATA%\\RMSV        logs  ->  %TEMP%\\frame.log
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

APP_NAME = "RMSV"
APP_VERSION = "1.0.0"
DEVELOPER = "Ko Win Htike"
# Optional tip jar (purely voluntary — nothing is unlocked, see docs).
SUPPORT_URL = "https://donate-win.netlify.app/"
#: Developer profiles shown in About / landing page / README.
SOCIAL_LINKS = (
    ("GitHub", "https://github.com/kowinhtike"),
    ("TikTok", "https://www.tiktok.com/@itbywinhtikeofficial"),
    ("YouTube", "https://www.youtube.com/@itbywinhtikeofficial"),
    ("Facebook", "https://www.facebook.com/share/19mqnRka3D/"),
    ("Telegram", "https://t.me/winailab"),
)

#: Folder that holds the Python sources (project root in a checkout, Resources/app in the bundle).
CODE_ROOT = Path(__file__).resolve().parent


def _env(env: dict | None) -> dict:
    return os.environ if env is None else env


def is_bundled(env: dict | None = None) -> bool:
    """True when running from inside RMSV.app (or RMSV_BUNDLED=1/0 forces the answer)."""
    env = _env(env)
    flag = str(env.get("RMSV_BUNDLED", "")).strip().lower()
    if flag in ("1", "true", "yes", "on"):
        return True
    if flag in ("0", "false", "no", "off"):
        return False
    # RMSV.app/Contents/Resources/app/paths.py  ->  RMSV.app/Contents/Info.plist
    return CODE_ROOT.name == "app" and (CODE_ROOT.parent.parent / "Info.plist").is_file()


def code_root() -> Path:
    """Folder holding the .py files and web/index.html."""
    return CODE_ROOT


def resource_root(env: dict | None = None) -> Path:
    """Folder holding models/ and vendor/ (project root or RMSV.app/Contents/Resources)."""
    env = _env(env)
    override = str(env.get("RMSV_RESOURCE_ROOT", "")).strip()
    if override:
        return Path(override).expanduser().resolve()
    if is_bundled(env):
        return CODE_ROOT.parent
    return CODE_ROOT


def models_dir(env: dict | None = None) -> Path:
    return resource_root(env) / "models"


def vendor_dir(env: dict | None = None) -> Path:
    return resource_root(env) / "vendor"


def web_dir() -> Path:
    return CODE_ROOT / "web"


def app_data_dir(app_name: str = APP_NAME, platform: str | None = None,
                 home: Path | str | None = None, env: dict | None = None) -> Path:
    """Per-user application data folder for the bundled app on each OS."""
    platform = sys.platform if platform is None else platform
    env = _env(env)
    home = Path.home() if home is None else Path(home)
    if platform == "darwin":
        return home / "Library" / "Application Support" / app_name
    if platform.startswith("win"):
        base = env.get("APPDATA")
        return (Path(base) if base else home / "AppData" / "Roaming") / app_name
    base = env.get("XDG_DATA_HOME")
    return (Path(base) if base else home / ".local" / "share") / app_name


def data_dir(env: dict | None = None, platform: str | None = None,
             home: Path | str | None = None) -> Path:
    """Folder for radio.json, region.json, toggle.json (and captures/ in dev)."""
    env = _env(env)
    override = str(env.get("RMSV_DATA_DIR", "")).strip()
    if override:
        return Path(override).expanduser().resolve()
    if is_bundled(env):
        return app_data_dir(APP_NAME, platform=platform, home=home, env=env)
    return CODE_ROOT


def log_dir(env: dict | None = None, platform: str | None = None) -> Path:
    """Folder for frame.log (watcher output) and web_gui.log (panel output)."""
    env = _env(env)
    override = str(env.get("RMSV_LOG_DIR", "")).strip()
    if override:
        return Path(override).expanduser().resolve()
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        return Path(tempfile.gettempdir())
    return Path("/tmp")


def data_file(name: str, env: dict | None = None, platform: str | None = None,
              home: Path | str | None = None) -> Path:
    return data_dir(env, platform=platform, home=home) / name


def settings_path(env: dict | None = None, platform: str | None = None,
                  home: Path | str | None = None) -> Path:
    """radio.json — panel settings."""
    return data_file("radio.json", env, platform, home)


def region_path(env: dict | None = None, platform: str | None = None,
                home: Path | str | None = None) -> Path:
    """region.json — the last watcher rectangle."""
    return data_file("region.json", env, platform, home)


def toggle_path(env: dict | None = None, platform: str | None = None,
                home: Path | str | None = None) -> Path:
    """toggle.json — floating container position, RECT switch state."""
    return data_file("toggle.json", env, platform, home)


def frame_log_path(env: dict | None = None, platform: str | None = None) -> Path:
    """frame.log — copy of the watcher output for debugging."""
    return log_dir(env, platform) / "frame.log"


def web_log_path(env: dict | None = None, platform: str | None = None) -> Path:
    """web_gui.log — copy of the web panel output (used by the app launcher)."""
    return log_dir(env, platform) / "web_gui.log"


def ensure_data_dir(env: dict | None = None, platform: str | None = None) -> Path:
    """Create the data folder when it does not exist yet (Application Support in the bundle)."""
    folder = data_dir(env, platform)
    folder.mkdir(parents=True, exist_ok=True)
    return folder
