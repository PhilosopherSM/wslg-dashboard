"""Pure-Linux application launcher for WSLg Dashboard (host or target Docker container)."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from typing import Any

from .env_detect import is_in_container


def _raise_windows_terminal() -> None:
    """Bring Windows Terminal to the foreground after spawning a tab from WSL."""
    ps = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    if not os.path.exists(ps):
        return
    cmd = (
        "Start-Sleep -Milliseconds 180;"
        "Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;using System.Text;"
        "public class WTFocus{public delegate bool EP(IntPtr h,IntPtr l);"
        "[DllImport(\"user32.dll\")]public static extern bool EnumWindows(EP p,IntPtr l);"
        "[DllImport(\"user32.dll\")]public static extern bool IsWindowVisible(IntPtr h);"
        "[DllImport(\"user32.dll\",CharSet=CharSet.Unicode)]public static extern int GetClassName(IntPtr h,StringBuilder s,int n);"
        "[DllImport(\"user32.dll\")]public static extern bool SetForegroundWindow(IntPtr h);"
        "[DllImport(\"user32.dll\")]public static extern bool ShowWindow(IntPtr h,int n);"
        "[DllImport(\"user32.dll\")]public static extern bool IsIconic(IntPtr h);"
        "[DllImport(\"user32.dll\")]public static extern void keybd_event(byte v,byte s,uint f,UIntPtr e);"
        "public static IntPtr Find(){IntPtr r=IntPtr.Zero;EnumWindows((h,l)=>{if(!IsWindowVisible(h))return true;"
        "var sb=new StringBuilder(128);GetClassName(h,sb,128);"
        "if(sb.ToString()==\"CASCADIA_HOSTING_WINDOW_CLASS\"){r=h;return false;}return true;},IntPtr.Zero);return r;}}';"
        "$h=[WTFocus]::Find();"
        "if($h -ne [IntPtr]::Zero){"
        "[WTFocus]::keybd_event(0x12,0,0,[UIntPtr]::Zero);[WTFocus]::keybd_event(0x12,0,2,[UIntPtr]::Zero);"
        "if([WTFocus]::IsIconic($h)){[WTFocus]::ShowWindow($h,9)|Out-Null};"
        "[WTFocus]::SetForegroundWindow($h)|Out-Null}"
    )
    subprocess.Popen([ps, "-NoProfile", "-WindowStyle", "Hidden", "-Command", cmd],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _spawn_terminal(title: str, command: str, container: str | None = None) -> bool:
    """Open a terminal window natively (wt.exe on WSL host, else Linux terminal)."""
    if container:
        docker_bin = "docker.exe" if (not is_in_container() and shutil.which("wt.exe")) else "docker"
        # Use interactive /bin/bash (not -l) so ~/.bashrc colors and prompt load cleanly
        shell_cmd = ["/bin/bash"] if command.strip() in ("/bin/bash", "bash", "/bin/sh", "sh") else ["bash", "-ic", command]
        argv = [
            docker_bin, "exec", "-it",
            "-e", "TERM=xterm-256color", "-e", "COLORTERM=truecolor",
            "-w", "/workspace", container,
        ] + shell_cmd
        wt = shutil.which("wt.exe")
        if not is_in_container() and wt:
            subprocess.Popen([wt, "-w", "0", "new-tab", "--title", title, "--"] + argv,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _raise_windows_terminal()
            return True
    else:
        if not is_in_container():
            wt = shutil.which("wt.exe")
            if wt:
                distro = os.environ.get("WSL_DISTRO_NAME", "")
                wsl_argv = ["wsl.exe", "-d", distro] if distro else ["wsl.exe"]
                shell_cmd = ["/bin/bash"] if command.strip() in ("/bin/bash", "bash", "/bin/sh", "sh") else ["bash", "-ic", command]
                subprocess.Popen(
                    [wt, "-w", "0", "new-tab", "--title", title, "--"] + wsl_argv + ["--"] + shell_cmd,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                _raise_windows_terminal()
                return True
    for term in ("kgx", "gnome-terminal", "xfce4-terminal", "x-terminal-emulator", "xterm"):
        found = shutil.which(term)
        if found:
            flag = "--" if term in ("kgx", "gnome-terminal") else "-e"
            subprocess.Popen([found, flag, "sh", "-lc", command],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    return False


def launch_app(entry: dict[str, Any], container: str | None = None) -> None:
    """Launch an application natively on host or inside a selected Docker container."""
    cmd = entry["command"]
    if entry.get("terminal"):
        if _spawn_terminal(entry["name"], cmd, container=container):
            return

    if container:
        wrapped = (
            f'if [ -S /display/wslg-runtime/wayland-0 ]; then '
            f'export WAYLAND_DISPLAY=/display/wslg-runtime/wayland-0; '
            f'else export WAYLAND_DISPLAY=/display/wayland-0; fi; '
            f'if command -v setpriv >/dev/null 2>&1; then '
            f'exec setpriv --no-new-privs sh -lc {shlex.quote(cmd)}; '
            f'else exec sh -lc {shlex.quote(cmd)}; fi'
        )
        subprocess.Popen(
            [
                "docker", "exec", "-d",
                "-e", "GTK_IM_MODULE=",
                "-e", "MOZ_ENABLE_WAYLAND=1",
                container, "sh", "-lc", wrapped,
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        return

    env = dict(os.environ)
    env.setdefault("MOZ_ENABLE_WAYLAND", "1")
    env.setdefault("GTK_USE_PORTAL", "0")
    if not is_in_container():
        # Prevent libadwaita / GTK4 apps (Files/Nautilus, Console/kgx) from blocking 25s
        # waiting for xdg-desktop-portal D-Bus activation timeout under WSLg,
        # and avoid Mesa llvmpipe/Vulkan software shader CPU spikes.
        env.setdefault("ADW_DISABLE_PORTAL", "1")
        env.setdefault("GDK_DEBUG", "no-portals")
        env.setdefault("GSK_RENDERER", "cairo")
        if os.path.exists("/mnt/wslg/runtime-dir/wayland-0"):
            xdg_rt = env.get("XDG_RUNTIME_DIR", "")
            if not (xdg_rt and os.path.exists(os.path.join(xdg_rt, "wayland-0"))):
                env["WAYLAND_DISPLAY"] = "/mnt/wslg/runtime-dir/wayland-0"
    if os.path.exists("/display/wayland-0"):
        env.setdefault("WAYLAND_DISPLAY", "/display/wayland-0")
        env.setdefault("GTK_IM_MODULE", "")

    argv = (
        ["setpriv", "--no-new-privs", "sh", "-lc", cmd]
        if (is_in_container() and shutil.which("setpriv"))
        else ["sh", "-lc", cmd]
    )
    subprocess.Popen(argv, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def launch_app_elevated(entry: dict[str, Any], password: str, container: str | None = None) -> tuple[bool, str]:
    """Launch a single explicitly authorized app with sudo, passing password via stdin only."""
    cmd = entry["command"]
    if container:
        chk = subprocess.run(
            ["docker", "exec", "-i", container, "sudo", "-S", "-p", "", "-v"],
            input=password + "\n", text=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=10, check=False,
        )
        if chk.returncode != 0:
            return False, "Authentication failed (incorrect password)."
        subprocess.Popen(
            [
                "docker", "exec", "-d", container,
                "sudo", "-n", "sh", "-lc",
                f'if [ -S /display/wslg-runtime/wayland-0 ]; then '
                f'export WAYLAND_DISPLAY=/display/wslg-runtime/wayland-0; '
                f'else export WAYLAND_DISPLAY=/display/wayland-0; fi; '
                f'export GTK_IM_MODULE= MOZ_ENABLE_WAYLAND=1; exec sh -lc {shlex.quote(cmd)}',
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        return True, f"Launched {entry['name']} as Administrator."

    env_pairs = ["MOZ_ENABLE_WAYLAND=1"]
    for key in ("WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "DISPLAY"):
        val = os.environ.get(key)
        if val:
            env_pairs.append(f"{key}={val}")
    if os.path.exists("/display/wayland-0") and not os.environ.get("WAYLAND_DISPLAY"):
        env_pairs.append("WAYLAND_DISPLAY=/display/wayland-0")

    chk = subprocess.run(
        ["sudo", "-S", "-p", "", "-v"],
        input=password + "\n", text=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=10, check=False,
    )
    if chk.returncode != 0:
        return False, "Authentication failed (incorrect password)."

    subprocess.Popen(
        ["sudo", "-n", "env"] + env_pairs + ["sh", "-lc", cmd],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )
    return True, f"Launched {entry['name']} as Administrator."
