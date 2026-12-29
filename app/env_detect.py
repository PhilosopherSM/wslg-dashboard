"""Detect whether WSLg Dashboard is running on a Linux host or inside a Docker container."""

from __future__ import annotations

import os
import pathlib
import socket


def is_in_container() -> bool:
    """Return True if running inside a Docker/OCI container."""
    if os.path.exists("/.dockerenv") or os.path.exists("/run/.containerenv"):
        return True
    try:
        cgroup = pathlib.Path("/proc/1/cgroup").read_text(encoding="utf-8", errors="ignore")
        if any(tok in cgroup for tok in ("docker", "containerd", "kubepods", "lxc")):
            return True
    except OSError:
        pass
    return False


def get_distro_name() -> str:
    """Read a short human-readable OS/distro name from /etc/os-release."""
    os_release = pathlib.Path("/etc/os-release")
    if os_release.is_file():
        for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    return "Linux"


def detect_environment() -> dict[str, str | bool]:
    """Return environment descriptor for the UI badge (HOST vs DOCKER)."""
    in_docker = is_in_container()
    if in_docker:
        label = os.environ.get("WSLG_DASHBOARD_ENV", "").strip() or socket.gethostname()
        return {
            "in_container": True,
            "kind": "DOCKER",
            "badge": f"DOCKER · {label}",
        }
    distro = get_distro_name()
    return {
        "in_container": False,
        "kind": "HOST",
        "badge": f"HOST · {distro}",
    }
