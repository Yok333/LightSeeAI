"""Application settings and folders.

Settings live in the user profile, never next to the code:
  Windows: %APPDATA%\\LightSeeAI\\config.json
  macOS:   ~/Library/Application Support/LightSeeAI/config.json
  Linux:   ~/.config/LightSeeAI/config.json
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = "LightSeeAI"
DEFAULT_API_BASE = "https://api.openai.com/v1"
DEFAULT_API_MODEL = "gpt-5.4-mini"
SETTINGS_VERSION = 2

LANGUAGES = {"en": "English", "es": "Spanish", "sv": "Swedish"}
TONES = ["professional", "artistic", "emotional", "documentary", "funny"]
ENGINES = ["auto", "demo", "local", "api"]


def resource_path(*parts: str) -> Path:
    """Return a bundled file, also inside the PyInstaller one-file folder."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base.joinpath(*parts)


def user_base() -> Path:
    """Return the per-user base folder of the app."""
    if os.name == "nt":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def app_dir() -> Path:
    """Return (and create) the folder of the app for this user.

    LightSeeAI sets LIGHTSEEAI_DIR to its "datos/ia" folder.
    """
    override = os.environ.get("LIGHTSEEAI_DIR", "").strip()
    path = Path(override) if override else user_base() / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass
class Settings:
    language: str = "en"
    tone: str = "artistic"
    photographer_mode: bool = True
    include_gps: bool = True
    caption_count: int = 1
    hashtag_count: int = 12
    engine: str = "auto"
    use_api: bool = True
    api_base_url: str = DEFAULT_API_BASE
    api_model: str = DEFAULT_API_MODEL
    api_key: str = ""
    style_samples: str = ""
    settings_version: int = SETTINGS_VERSION

    def resolved_key(self) -> str:
        """Return the API key from settings, or OPENAI_API_KEY from the environment."""
        return self.api_key.strip() or os.environ.get("OPENAI_API_KEY", "").strip()

    def api_ready(self) -> bool:
        return bool(self.use_api and self.resolved_key())

    def engine_label(self) -> str:
        from .languages import t

        if self.engine == "local":
            return t(self.language, "engine_local")
        if self.engine == "api":
            api = t(self.language, "api")
            return f"{api} · {self.api_model}" if self.resolved_key() else api
        if self.engine == "demo":
            return t(self.language, "demo")
        if self.api_ready():
            return f"{t(self.language, 'api')} · {self.api_model}"
        return t(self.language, "engine_auto")


def _clamp(value, low: int, high: int, fallback: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return fallback


def normalize(settings: Settings) -> Settings:
    """Clamp values so a broken config file cannot break the app."""
    if settings.language not in LANGUAGES:
        settings.language = "en"
    if settings.tone not in TONES:
        settings.tone = "artistic"
    if settings.engine not in ENGINES:
        settings.engine = "auto"
    settings.use_api = settings.engine != "demo"
    settings.caption_count = _clamp(settings.caption_count, 1, 5, 1)
    settings.hashtag_count = _clamp(settings.hashtag_count, 5, 30, 12)
    if not str(settings.api_base_url).strip():
        settings.api_base_url = DEFAULT_API_BASE
    if not str(settings.api_model).strip():
        settings.api_model = DEFAULT_API_MODEL
    settings.api_key = str(settings.api_key or "").strip()
    # Texts of the user, given by the app for this call only; not kept on disk.
    settings.style_samples = str(settings.style_samples or "").strip()[:4000]
    settings.include_gps = bool(settings.include_gps)
    settings.settings_version = SETTINGS_VERSION
    return settings


def load_settings(path: Path | None = None) -> Settings:
    file = Path(path) if path else app_dir() / "config.json"
    data: dict = {}
    if file.exists():
        try:
            loaded = json.loads(file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, ValueError):
            data = {}
    data = dict(data)
    data.pop("style_samples", None)
    try:
        version = int(data.get("settings_version", 1))
    except (TypeError, ValueError):
        version = 1
    if version < SETTINGS_VERSION:
        # Versions before 2 started in Spanish. Move the old default to English,
        # but keep an explicit Spanish choice made after the migration.
        if data.get("language", "es") == "es":
            data["language"] = "en"
        data["settings_version"] = SETTINGS_VERSION
    if "engine" not in data:
        # Older config files only had a boolean. Keep the old behaviour and let
        # "auto" pick the local engine once its model is installed.
        if data.get("use_api") is False:
            data["engine"] = "demo"
        elif str(data.get("api_key") or os.environ.get("OPENAI_API_KEY", "")).strip():
            data["engine"] = "api"
        else:
            data["engine"] = "auto"
    known = set(Settings.__dataclass_fields__)
    return normalize(Settings(**{k: v for k, v in data.items() if k in known}))


def save_settings(settings: Settings, path: Path | None = None) -> Path:
    file = Path(path) if path else app_dir() / "config.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(settings)
    # The user's voice examples live in the app, not in this file.
    data.pop("style_samples", None)
    file.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if os.name != "nt":
        try:
            os.chmod(file, 0o600)
        except OSError:
            pass
    return file
