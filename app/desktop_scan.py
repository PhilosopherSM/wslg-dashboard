"""Discover installed Linux GUI applications from XDG .desktop files."""

from __future__ import annotations

import configparser
import pathlib
import shlex
import shutil
from typing import Any

DESKTOP_DIRS = (
    pathlib.Path.home() / ".local" / "share" / "applications",
    pathlib.Path("/usr/local/share/applications"),
    pathlib.Path("/usr/share/applications"),
)

_FIELD_CODES = frozenset({
    "%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%i", "%c", "%k", "%v", "%m",
})


def clean_exec(exec_line: str) -> str:
    """Strip freedesktop Exec field codes while preserving argument quoting."""
    try:
        tokens = shlex.split(exec_line)
    except ValueError:
        tokens = exec_line.split()
    cleaned = [tok for tok in tokens if tok not in _FIELD_CODES]
    return " ".join(shlex.quote(tok) for tok in cleaned)


def parse_desktop_text(app_id: str, text: str, source: str = "desktop") -> dict[str, Any] | None:
    """Parse raw .desktop file content into a normalized app descriptor."""
    parser = configparser.RawConfigParser(interpolation=None, strict=False)
    try:
        parser.read_string(text)
    except configparser.Error:
        return None

    if not parser.has_section("Desktop Entry"):
        return None

    entry = parser["Desktop Entry"]
    if entry.get("Type", "").strip() != "Application":
        return None
    if entry.get("NoDisplay", "false").strip().lower() == "true":
        return None
    if entry.get("Hidden", "false").strip().lower() == "true":
        return None
    if entry.get("X-WSLg-Dashboard-Sync", "false").strip().lower() == "true":
        return None

    try_exec = entry.get("TryExec", "").strip()
    if try_exec and source == "desktop" and shutil.which(try_exec) is None:
        return None

    name = entry.get("Name", "").strip()
    raw_exec = entry.get("Exec", "").strip()
    if not name or not raw_exec:
        return None

    return {
        "id": f"{source}:{app_id}",
        "name": name,
        "command": clean_exec(raw_exec),
        "icon": entry.get("Icon", "").strip(),
        "terminal": entry.get("Terminal", "false").strip().lower() == "true",
        "comment": entry.get("Comment", "").strip(),
        "source": source,
    }


def scan_desktop_apps(extra_dirs: list[pathlib.Path] | None = None) -> list[dict[str, Any]]:
    """Scan local XDG .desktop directories and return sorted visible applications."""
    dirs = extra_dirs if extra_dirs is not None else list(DESKTOP_DIRS)
    seen_ids: set[str] = set()
    apps: list[dict[str, Any]] = []

    for directory in dirs:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            if path.stem in seen_ids:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            parsed = parse_desktop_text(path.stem, text, source="desktop")
            if parsed is None:
                continue
            seen_ids.add(path.stem)
            apps.append(parsed)

    apps.sort(key=lambda item: item["name"].lower())
    return apps
