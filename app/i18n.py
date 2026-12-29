"""Lightweight JSON-based i18n loader with auto-discovery for WSLg Dashboard."""

from __future__ import annotations

import json
import pathlib
from typing import Any

LOCALES_DIR = pathlib.Path(__file__).resolve().parent.parent / "locales"


def available_locales(locales_dir: pathlib.Path | None = None) -> list[tuple[str, str]]:
    """Return sorted list of (code, display_name) discovered from locales/*.json."""
    base = locales_dir or LOCALES_DIR
    found: list[tuple[str, str]] = []
    if base.is_dir():
        for path in sorted(base.glob("*.json")):
            code = path.stem
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                name = str(data.get("_name") or code)
            except (OSError, json.JSONDecodeError):
                name = code
            found.append((code, name))
    if not found:
        found.append(("en", "English"))
    return found


class Translator:
    """Lookup UI strings by key with automatic fallback to English."""

    def __init__(self, lang: str = "en", locales_dir: pathlib.Path | None = None):
        self.locales_dir = locales_dir or LOCALES_DIR
        self._fallback = self._load_file("en")
        self.lang = "en"
        self._strings: dict[str, str] = {}
        self.set_language(lang)

    def _load_file(self, code: str) -> dict[str, str]:
        path = self.locales_dir / f"{code}.json"
        if path.is_file():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return {str(k): str(v) for k, v in raw.items()}
            except (OSError, json.JSONDecodeError):
                pass
        return {}

    def set_language(self, lang: str) -> None:
        loaded = self._load_file(lang)
        if loaded:
            self.lang = lang
            self._strings = loaded
        else:
            self.lang = "en"
            self._strings = dict(self._fallback)

    def t(self, key: str, **kwargs: Any) -> str:
        template = self._strings.get(key) or self._fallback.get(key) or key
        if kwargs:
            try:
                return template.format(**kwargs)
            except (KeyError, ValueError):
                return template
        return template
