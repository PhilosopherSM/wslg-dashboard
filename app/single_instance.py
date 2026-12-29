"""Single-instance file lock with optional Windows WSLg focus helper."""

from __future__ import annotations

import fcntl
import os
import subprocess
from typing import IO

from .config import get_config_dir


def bring_wslg_window_to_front(window_title: str) -> None:
    """Restore and focus an existing WSLg window on Windows using EnumWindows."""
    ps = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    if not os.path.exists(ps):
        return
    safe_title = window_title.replace("'", "''")
    cmd = (
        "Add-Type -TypeDefinition 'using System;using System.Runtime.InteropServices;using System.Text;"
        "public class WSLgDashWin{"
        "public delegate bool EnumProc(IntPtr h,IntPtr l);"
        "[DllImport(\"user32.dll\")]public static extern bool EnumWindows(EnumProc p,IntPtr l);"
        "[DllImport(\"user32.dll\")]public static extern bool IsWindowVisible(IntPtr h);"
        "[DllImport(\"user32.dll\",CharSet=CharSet.Unicode)]public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);"
        "[DllImport(\"user32.dll\")]public static extern bool SetForegroundWindow(IntPtr h);"
        "[DllImport(\"user32.dll\")]public static extern bool ShowWindow(IntPtr h,int n);"
        "[DllImport(\"user32.dll\")]public static extern bool IsIconic(IntPtr h);"
        "[DllImport(\"user32.dll\")]public static extern void keybd_event(byte bVk,byte bScan,uint dwFlags,UIntPtr dwExtraInfo);"
        "public static IntPtr Find(string prefix){IntPtr r=IntPtr.Zero;EnumWindows((h,l)=>{"
        "if(!IsWindowVisible(h))return true;var sb=new StringBuilder(256);GetWindowText(h,sb,256);"
        "if(sb.ToString().StartsWith(prefix,StringComparison.OrdinalIgnoreCase)){r=h;return false;}return true;},IntPtr.Zero);return r;}}';"
        f"$h=[WSLgDashWin]::Find('{safe_title}');"
        "if($h -ne [IntPtr]::Zero){"
        "[WSLgDashWin]::keybd_event(0x12,0,0,[UIntPtr]::Zero);[WSLgDashWin]::keybd_event(0x12,0,2,[UIntPtr]::Zero);"
        "if([WSLgDashWin]::IsIconic($h)){[WSLgDashWin]::ShowWindow($h,9)|Out-Null};"
        "[WSLgDashWin]::SetForegroundWindow($h)|Out-Null}"
    )
    subprocess.Popen(
        [ps, "-NoProfile", "-WindowStyle", "Hidden", "-Command", cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def acquire_single_instance(window_title: str, focus_existing: bool = True) -> IO[str] | None:
    """Acquire an exclusive non-blocking lock. Returns open handle, or None if already running."""
    cfg_dir = get_config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    handle = open(cfg_dir / "instance.lock", "w", encoding="utf-8")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return handle
    except BlockingIOError:
        handle.close()
        if focus_existing:
            bring_wslg_window_to_front(window_title)
        return None
