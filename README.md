<div align="center">

# WSLg Dashboard

A native Wayland app launcher for WSLg — launch Linux GUI apps on your WSL host or inside Docker containers as independent Windows windows, without a nested desktop.

[![Wayland](https://img.shields.io/badge/Wayland-xdg--shell-34d399?style=flat-square)](#)
[![GTK3](https://img.shields.io/badge/UI-GTK3-60a5fa?style=flat-square)](#)
[![Platform](https://img.shields.io/badge/Platform-WSLg%20%2F%20Linux-a78bfa?style=flat-square)](#)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue?style=flat-square)](LICENSE)

English | [简体中文](README.zh-CN.md)

<br/>

<img src="assets/screenshot.png" alt="WSLg Dashboard Screenshot" width="460" />

</div>

---

## Motivation

Running a full nested desktop (XFCE / GNOME / VNC) in WSL traps every Linux window inside one monolithic window. **WSLg Dashboard** provides a lightweight launcher while keeping every app an independent native Windows window.

<p align="center"><img src="assets/architecture.svg" alt="Nested Desktop vs WSLg Dashboard" width="760" /></p>

### Features

- **Home Screen + All Apps (A–Z) Library** — Segmented `[ Home | All Apps ]` switcher for instant zero-lag toggling; pin, remove from Home, or launch any app with `Run as Administrator...` from the right-click menu.
- **Unified Space Switcher (`DOCKER` & `HOST`)** — Runs on the WSL host (containers never mount `docker.sock`), discovers running GUI Docker containers via a top-left dropdown, supports both native Linux `Console` and `Console (Windows)`, and isolates container apps under `setpriv --no-new-privs`.
- **Automatic refresh and taskbar icons** — Dashboard watches `inotify` and `docker events`, reconnects after an engine restart and rescans for workspaces. Even when only Host is visible, open the space menu and choose **Rescan Spaces & Apps** to retry immediately. Docker discovery failures preserve the last successful list. Taskbar icons sync at 256×256.
  Synced shortcuts use `wslg-dashboard --launch-docker CONTAINER APP_ID` to keep long application arguments out of the Windows taskbar command. The target container must be running. Opening its space updates older Dashboard-managed entries. If WSLg still uses a cached command, save work, quit Docker Desktop and restart WSL with `wsl --shutdown` in PowerShell. This stops all WSL distributions.
- **Preferences, i18n & Non-Intrusive Updates** — Light/Dark themes, keyboard scaling (`Ctrl +` / `Ctrl -` / `Ctrl 0`), extensible JSON locales (`locales/en.json`, `locales/zh_CN.json`), and an About dialog with GitHub Releases update checks.

---

## Installation

> Run the commands below inside your **Ubuntu WSL terminal**. No Windows-side configuration is needed — WSLg automatically adds **WSLg Dashboard (Ubuntu)** to your Windows Start Menu.

### Option 1: APT Repository (Recommended — supports `apt upgrade`)

```bash
echo "deb [trusted=yes] https://philosophersm.github.io/wslg-dashboard stable main" | sudo tee /etc/apt/sources.list.d/wslg-dashboard.list
sudo apt update && sudo apt install -y wslg-dashboard
wslg-dashboard --check
wslg-dashboard
```

Update anytime with `sudo apt update && sudo apt upgrade wslg-dashboard`, or uninstall with `sudo apt remove wslg-dashboard`.

### Option 2: Direct `.deb` Package

Download `wslg-dashboard.deb` from [Releases](https://github.com/PhilosopherSM/wslg-dashboard/releases) (or build locally with `./scripts/build-deb.sh`) and install:

```bash
sudo apt install ./wslg-dashboard.deb
```

### Option 3: Install from Source

```bash
sudo apt update && sudo apt install -y python3-gi gir1.2-gtk-3.0 adwaita-icon-theme
git clone https://github.com/PhilosopherSM/wslg-dashboard.git
cd wslg-dashboard && ./install.sh
wslg-dashboard --check
wslg-dashboard
```

Uninstall anytime with `./install.sh --uninstall`.

---

## Configuration

Configuration lives in `~/.config/wslg-dashboard/config.json`:

```json
{
  "title": "WSLg Dashboard",
  "theme": "light",
  "ui_scale": 1.15,
  "pinned": [],
  "hidden": [],
  "custom_apps": [],
  "status_command": "",
  "actions": []
}
```

- `status_command`: Optional command whose stdout refreshes the header subtitle.
- `actions`: Optional bottom action buttons (`[{ "label": "...", "command": "..." }]`).

---

<details>
<summary><strong>Architecture & WSLg Ecosystem Fixes</strong></summary>

### Modules

| Module | Responsibility |
| :--- | :--- |
| `app/main.py` | GTK3 Wayland UI, `--check` self-test, app grid |
| `app/desktop_scan.py` | Freedesktop `.desktop` parser with `%f`/`%u` field-code stripping |
| `app/env_detect.py` | Automatic `HOST` vs `DOCKER` environment detection |
| `app/launcher.py` | Pure-Linux app launcher with `setpriv --no-new-privs` in containers |
| `app/single_instance.py` | `flock` single-instance lock + Win32 `EnumWindows` focus helper |
| `app/config.py` | Atomic XDG JSON config persistence |
| `app/styles.py` | Scalable Light / Dark GTK3 CSS themes |

### Companion WSLg Fixes

For high-DPI Windows 11 with CJK input or voice dictation, see [`docs/display.md`](https://github.com/PhilosopherSM/claude-one-exit/blob/main/docs/display.md) in [Claude One Exit](https://github.com/PhilosopherSM/claude-one-exit):

- **HiDPI pointer hotspot alignment** (`weston-hotspot.patch`)
- **Taskbar icon `app_id` matching** (`weston-taskbar-app-id.patch`)
- **Windows IME (`WSLDVCPlugin`)** — standalone Chinese punctuation tested; general dictation remains unverified
- **Screenshot clipboard bridge** (`Bridge-Claude-Screenshot.ps1`) — optional helper, not automatically started by Dashboard

</details>

---

## Testing

```bash
python3 -W error -m unittest discover -s tests -v
```

---

## Companion Project

Need **single-exit network isolation** for your Docker GUI containers (Tailscale Exit Node + Mihomo upstream proxy, fail-closed firewall, shared persistent volumes)? Check out **[Claude One Exit](https://github.com/PhilosopherSM/claude-one-exit)**.
