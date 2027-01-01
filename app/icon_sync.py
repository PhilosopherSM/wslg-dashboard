"""Automatic high-DPI (256x256) WSLg taskbar icon sync for Docker container applications."""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import tempfile
from typing import Any

SYNC_ICON_DIR = pathlib.Path("/usr/local/share/wslg-dashboard/icons")
SYNC_APP_DIRS = (
    pathlib.Path("/usr/local/share/applications"),
    pathlib.Path("/usr/share/applications"),
)
TARGET_ICON_SIZE = 256


def _extract_icon_from_container(container: str, icon_name: str, dest_png: pathlib.Path) -> bool:
    """Locate the highest-resolution icon inside `container` and render it as a crisp 256x256 PNG."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    if not icon_name:
        return False

    find_script = (
        'icon="$1"; '
        'if [ -f "$icon" ]; then echo "$icon"; exit 0; fi; '
        'for dir in '
        '/usr/share/icons/hicolor/scalable/apps '
        '/usr/share/icons/hicolor/512x512/apps '
        '/usr/share/icons/hicolor/256x256/apps '
        '/usr/share/icons/hicolor/128x128/apps '
        '/usr/share/icons/Adwaita/scalable/apps '
        '/usr/share/pixmaps '
        '/usr/local/share/icons; do '
        '  for ext in .svg .png ""; do '
        '    [ -f "$dir/$icon$ext" ] && { echo "$dir/$icon$ext"; exit 0; }; '
        '  done; '
        'done; '
        'exit 1'
    )
    res = subprocess.run(
        ["docker", "exec", container, "sh", "-c", find_script, "sh", icon_name],
        capture_output=True, text=True, timeout=3, check=False,
    )
    src_path = res.stdout.strip()
    if res.returncode != 0 or not src_path:
        return False

    raw = subprocess.run(
        ["docker", "exec", container, "cat", src_path],
        capture_output=True, timeout=4, check=False,
    )
    if raw.returncode != 0 or not raw.stdout:
        return False

    suffix = pathlib.Path(src_path).suffix or ".png"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tf:
        tf.write(raw.stdout)
        tmp_path = tf.name

    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(tmp_path, TARGET_ICON_SIZE, TARGET_ICON_SIZE, True)
        dest_png.parent.mkdir(parents=True, exist_ok=True)
        pb.savev(str(dest_png), "png", [], [])
        return True
    except Exception:
        return False
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _pick_writable_app_dir() -> pathlib.Path | None:
    for d in SYNC_APP_DIRS:
        if d.is_dir() and os.access(d, os.W_OK):
            return d
    return None


def taskbar_command(container: str, app_id: str) -> str | None:
    # WSLDVCPlugin adds the wslg.exe path and distro arguments in a MAX_PATH
    # buffer. Resolve the full command inside Docker at launch time instead.
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', container):
        return None
    if not re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_.+-]*', app_id):
        return None
    cmd = f'wslg-dashboard --launch-docker {container} {app_id}'
    return cmd if len(cmd) <= 150 else None


def sync_container_icons(container: str, apps: list[dict[str, Any]]) -> int:
    """Sync missing 256x256 PNG taskbar icons & .desktop entries for all apps in `container`."""
    app_dir = _pick_writable_app_dir()
    if app_dir is None:
        return 0
    if not (SYNC_ICON_DIR.is_dir() and os.access(SYNC_ICON_DIR, os.W_OK)):
        try:
            SYNC_ICON_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            return 0

    synced = 0
    for app in apps:
        raw_id = str(app.get("id", ""))
        app_id = raw_id.split(":", 2)[-1] if ":" in raw_id else raw_id
        command = taskbar_command(container, app_id)
        if not command:
            continue

        # Never overwrite native Ubuntu .desktop files that weren't created by us
        desktop_file = app_dir / f"{app_id}.desktop"
        content = ''
        if desktop_file.is_symlink():
            continue
        if desktop_file.exists():
            try:
                content = desktop_file.read_text(encoding="utf-8", errors="ignore")
                if "X-WSLg-Dashboard-Sync=true" not in content.splitlines():
                    continue
            except OSError:
                continue

        # Migrate cached entries even if the PNG already exists.
        icon_png = SYNC_ICON_DIR / f"{app_id}.png"
        if icon_png.is_symlink():
            continue

        icon_spec = str(app.get("icon", "")).strip()
        if not icon_png.is_file() and not _extract_icon_from_container(container, icon_spec, icon_png):
            continue

        label = ' '.join(str(app.get('name', app_id)).splitlines())
        entry_text = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={label}\n"
            f"Exec={command}\n"
            f"Icon={icon_png}\n"
            "Terminal=false\n"
            "Categories=Utility;\n"
            "X-WSLg-Dashboard-Sync=true\n"
        )
        if entry_text == content:
            continue
        try:
            with tempfile.TemporaryDirectory(dir=app_dir) as stage:
                pending = pathlib.Path(stage) / desktop_file.name
                pending.write_text(entry_text, encoding="utf-8")
                pending.chmod(0o644)
                pending.replace(desktop_file)
            synced += 1
        except OSError:
            continue
    return synced
