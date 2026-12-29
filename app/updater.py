"""Non-intrusive GitHub Releases update checker for WSLg Dashboard."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

REPO_URL = "https://github.com/PhilosopherSM/wslg-dashboard"
RELEASES_API = "https://api.github.com/repos/PhilosopherSM/wslg-dashboard/releases/latest"


def parse_version(tag: str) -> tuple[int, ...]:
    cleaned = tag.strip().lstrip("vV")
    parts: list[int] = []
    for seg in cleaned.split("."):
        digits = "".join(ch for ch in seg if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def check_latest_release(current_version: str, timeout: float = 5.0) -> tuple[str, str, str]:
    """Check GitHub Releases API. Returns (status, latest_version, html_url).

    status is one of: 'update_available', 'up_to_date', 'error'.
    """
    req = urllib.request.Request(
        RELEASES_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"wslg-dashboard/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        tag = str(data.get("tag_name") or "").strip()
        url = str(data.get("html_url") or REPO_URL).strip()
        if not tag:
            return ("up_to_date", current_version, url)
        latest = tag.lstrip("vV")
        if parse_version(latest) > parse_version(current_version):
            return ("update_available", latest, url)
        return ("up_to_date", latest, url)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            # No formal release published yet -> treat current version as up-to-date
            return ("up_to_date", current_version, REPO_URL)
        return ("error", "", REPO_URL)
    except Exception:
        return ("error", "", REPO_URL)
