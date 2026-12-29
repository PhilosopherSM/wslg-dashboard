"""Configuration persistence for WSLg Dashboard."""

from __future__ import annotations

import json
import os
import pathlib
from typing import Any


def get_config_dir() -> pathlib.Path:
    """Resolve XDG config directory dynamically (supports XDG_CONFIG_HOME overrides for testing)."""
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = pathlib.Path(xdg) if xdg else (pathlib.Path.home() / ".config")
    return base / "wslg-dashboard"


def get_config_file() -> pathlib.Path:
    return get_config_dir() / "config.json"


DEFAULT_CONFIG: dict[str, Any] = {
    "title": "WSLg Dashboard",
    "theme": "light",
    "language": "en",
    "ui_scale": 1.15,
    "home_apps": {},  # space_id -> list[app_id] shown on the Home grid
    "pinned": [],
    "custom_apps": [],
    "status_command": "",
    "actions": [],
}


def load_config() -> dict[str, Any]:
    """Load user configuration merged with defaults."""
    cfg_file = get_config_file()
    if cfg_file.is_file():
        try:
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                merged = dict(DEFAULT_CONFIG)
                merged.update(data)
                if not isinstance(merged.get("home_apps"), dict):
                    merged["home_apps"] = {}
                return merged
        except (OSError, json.JSONDecodeError):
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg: dict[str, Any]) -> None:
    """Persist configuration atomically."""
    cfg_dir = get_config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_file = get_config_file()
    tmp_file = cfg_file.with_suffix(".tmp")
    tmp_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_file.replace(cfg_file)
