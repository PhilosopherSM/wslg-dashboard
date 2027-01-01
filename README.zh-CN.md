<div align="center">

# WSLg Dashboard

专为 WSLg 打造的原生 Wayland 应用启动面板 —— 在 WSL 宿主机或 Docker 容器内集中启动 Linux GUI 应用，每个软件独立原生弹窗，告别臃肿的嵌套桌面。

[![Wayland](https://img.shields.io/badge/Wayland-xdg--shell-34d399?style=flat-square)](#)
[![GTK3](https://img.shields.io/badge/UI-GTK3-60a5fa?style=flat-square)](#)
[![Platform](https://img.shields.io/badge/Platform-WSLg%20%2F%20Linux-a78bfa?style=flat-square)](#)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue?style=flat-square)](LICENSE)

[English](README.md) | 简体中文

<br/>

<img src="assets/screenshot.png" alt="WSLg Dashboard 真机运行截图" width="460" />

</div>

---

## 设计动机

在 WSL 里跑整套嵌套桌面（XFCE / GNOME / VNC）会把所有 Linux 窗口关进同一个黑盒。**WSLg Dashboard** 提供轻量的应用集中启动面板，同时让每个应用都保持独立的 Windows 原生窗口。

<p align="center"><img src="assets/architecture.zh-CN.svg" alt="嵌套桌面 vs WSLg Dashboard 对比" width="760" /></p>

### 核心特性

- **主屏 + 全部应用（A–Z）库** — 顶部分段切换器 `[ Home | All Apps ]` 零延迟瞬切；右键支持置顶、移出主页以及 `Run as Administrator...` 显式提权启动。
- **统一空间切换（`DOCKER` 与 `HOST`）** — 运行在 WSL 宿主机上（容器永不挂载 `docker.sock`），左上角下拉切换运行中的 GUI Docker 容器与宿主机，支持纯 Linux 原生 `Console` 与 `Console (Windows)`，容器内默认以 `setpriv --no-new-privs` 运行。
- **自动刷新与任务栏图标同步** — 监听 `inotify` 和 `docker events`。Docker 引擎重启后自动重连并重新扫描。暂时无法访问引擎时保留上次成功的列表，即使只有宿主机，也能打开空间菜单点击**重新扫描空间与应用**立即重试。任务栏图标按 256×256 同步。
  同步的快捷方式使用 `wslg-dashboard --launch-docker 容器名 应用ID`，在启动时读取完整参数，避免 Windows 任务栏命令过长。目标容器需要处于运行状态。打开对应空间会更新旧版 Dashboard 生成的入口。如果 WSLg 仍缓存了旧命令，请先保存工作并退出 Docker Desktop，再在 PowerShell 执行 `wsl --shutdown`。该命令会停止所有 WSL 发行版。
- **偏好设置、可扩展多语言与更新检查** — 支持浅色/深色主题、快捷键缩放（`Ctrl +` / `Ctrl -` / `Ctrl 0`）、独立 JSON 语言包（`locales/en.json`、`locales/zh_CN.json`），以及带 GitHub Releases 更新检查的「关于」页面。

---

## 安装方式

> 以下命令均在 **Ubuntu WSL 终端** 内执行。**Windows 侧无需任何配置** —— 安装完成后 WSLg 会自动在 Windows 开始菜单中生成 **WSLg Dashboard (Ubuntu)** 快捷方式。

### 方式一：通过 APT 仓库安装（推荐，支持 `apt upgrade` 一键更新）

```bash
echo "deb [trusted=yes] https://philosophersm.github.io/wslg-dashboard stable main" | sudo tee /etc/apt/sources.list.d/wslg-dashboard.list
sudo apt update && sudo apt install -y wslg-dashboard
wslg-dashboard --check
wslg-dashboard
```

后续升级只需运行 `sudo apt update && sudo apt upgrade wslg-dashboard`，卸载执行 `sudo apt remove wslg-dashboard`。

### 方式二：直接下载 `.deb` 包安装

从 [Releases](https://github.com/PhilosopherSM/wslg-dashboard/releases) 下载 `wslg-dashboard.deb`（或本地运行 `./scripts/build-deb.sh` 构建）：

```bash
sudo apt install ./wslg-dashboard.deb
```

### 方式三：从源码安装

```bash
sudo apt update && sudo apt install -y python3-gi gir1.2-gtk-3.0 adwaita-icon-theme
git clone https://github.com/PhilosopherSM/wslg-dashboard.git
cd wslg-dashboard && ./install.sh
wslg-dashboard --check
wslg-dashboard
```

随时可执行 `./install.sh --uninstall` 卸载。

---

## 配置

配置文件位于 `~/.config/wslg-dashboard/config.json`：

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

- `status_command`：可选命令，定时刷新标题栏副标题。
- `actions`：可选底部操作按钮（`[{ "label": "...", "command": "..." }]`）。

---

<details>
<summary><strong>模块架构与 WSLg 显示/输入增强</strong></summary>

### 模块划分

| 模块 | 职责 |
| :--- | :--- |
| `app/main.py` | GTK3 Wayland 主界面、`--check` 自检与应用网格 |
| `app/desktop_scan.py` | Freedesktop `.desktop` 解析器（自动过滤 `%f`/`%u` 占位符） |
| `app/env_detect.py` | 自动识别 `HOST` 与 `DOCKER` 运行环境 |
| `app/launcher.py` | 纯 Linux 启动器（容器内自动 `setpriv --no-new-privs`） |
| `app/single_instance.py` | `flock` 单实例锁与 Win32 `EnumWindows` 置顶 |
| `app/config.py` | XDG JSON 配置原子读写 |
| `app/styles.py` | 可缩放浅色/深色 GTK3 CSS 主题 |

### 配套 WSLg 显示与输入修复

如果你在 Windows 11 高分屏下使用中文输入法或语音转文字工具，可参考 [Claude One Exit](https://github.com/PhilosopherSM/claude-one-exit) 的 [`docs/display.md`](https://github.com/PhilosopherSM/claude-one-exit/blob/main/docs/display.md)：

- **高分屏指针热点对齐**（`weston-hotspot.patch`）
- **Windows 任务栏图标 `app_id` 精确匹配**（`weston-taskbar-app-id.patch`）
- **Windows 输入法（`WSLDVCPlugin`）** — 已验证独立中文标点，通用听写尚待验证
- **截图剪贴板桥接**（`Bridge-Claude-Screenshot.ps1`）— 可选助手，Dashboard 不会自动启动

</details>

---

## 测试

```bash
python3 -W error -m unittest discover -s tests -v
```

---

## 推荐搭配

需要为 Docker GUI 容器配置**单出口网络隔离**（Tailscale 出口节点 + Mihomo 上游代理、零泄露防火墙、共享持久化数据卷）？欢迎查看 **[Claude One Exit](https://github.com/PhilosopherSM/claude-one-exit)**。
