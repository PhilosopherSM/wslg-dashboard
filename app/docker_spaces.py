"""Discover running GUI-capable Docker containers and scan their installed .desktop apps."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from .desktop_scan import parse_desktop_text

_GUI_MOUNT_PREFIXES = ("/display", "/mnt/wslg", "/tmp/.X11-unix")


def _has_gui_mount(mounts: list[dict[str, Any]]) -> bool:
    for mount in mounts:
        dest = str(mount.get("Destination", ""))
        if any(dest == p or dest.startswith(p + "/") for p in _GUI_MOUNT_PREFIXES):
            return True
    return False


def _friendly_label(name: str, labels: dict[str, str]) -> str:
    custom = labels.get("wslg.dashboard.name", "").strip()
    if custom:
        return custom
    service = labels.get("com.docker.compose.service", "").strip()
    if service in ("desktop", "browser", "workspace"):
        return "Workspace"
    if service:
        return service.replace("-", " ").replace("_", " ").title()
    return name


def list_gui_containers() -> list[dict[str, str]]:
    """Return running Docker containers that have a GUI display mount (Wayland/X11)."""
    if not shutil.which("docker"):
        return []
    try:
        ids_out = subprocess.check_output(
            ["docker", "ps", "-q"], stderr=subprocess.DEVNULL, text=True, timeout=2
        ).strip()
        if not ids_out:
            return []
        raw = subprocess.check_output(
            ["docker", "inspect"] + ids_out.splitlines(),
            stderr=subprocess.DEVNULL, text=True, timeout=3,
        )
        items = json.loads(raw)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return []

    spaces: list[dict[str, str]] = []
    for item in items:
        name = str(item.get("Name", "")).lstrip("/")
        config = item.get("Config") or {}
        labels = config.get("Labels") or {}
        mounts = item.get("Mounts") or []
        if not (_has_gui_mount(mounts) or labels.get("wslg.dashboard") == "true"):
            continue
        spaces.append({
            "id": f"docker:{name}",
            "container": name,
            "label": _friendly_label(name, labels),
            "badge": f"DOCKER · {_friendly_label(name, labels)}",
            "image": str(config.get("Image", "")),
        })
    spaces.sort(key=lambda s: (s["label"].lower(), s["container"].lower()))
    return spaces


def scan_container_desktop_apps(container: str) -> list[dict[str, Any]]:
    """Scan .desktop files installed inside a running Docker container (preferring /usr/local)."""
    script = (
        'for f in /usr/local/share/applications/*.desktop /usr/share/applications/*.desktop; do '
        '[ -f "$f" ] || continue; '
        'printf "===FILE:%s===\\n" "$(basename "$f" .desktop)"; '
        'cat "$f"; '
        'printf "\\n"; '
        'done'
    )
    try:
        out = subprocess.check_output(
            ["docker", "exec", container, "sh", "-c", script],
            stderr=subprocess.DEVNULL, text=True, timeout=4,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    apps: list[dict[str, Any]] = []
    seen: set[str] = set()
    current_id: str | None = None
    buf: list[str] = []

    def flush() -> None:
        if current_id and current_id not in seen:
            parsed = parse_desktop_text(current_id, "\n".join(buf), source=f"docker:{container}")
            if parsed is not None:
                seen.add(current_id)
                apps.append(parsed)

    for line in out.splitlines():
        if line.startswith("===FILE:") and line.endswith("==="):
            flush()
            current_id = line[len("===FILE:"):-len("===")].strip()
            buf = []
        else:
            buf.append(line)
    flush()

    apps.sort(key=lambda item: item["name"].lower())
    return apps
