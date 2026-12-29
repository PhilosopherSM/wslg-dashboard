#!/usr/bin/env python3
"""Native GTK3 password prompt for explicit elevation (Run as Administrator / SUDO_ASKPASS)."""

from __future__ import annotations

import os
import sys

if os.path.exists("/display/wayland-0"):
    os.environ.setdefault("WAYLAND_DISPLAY", "/display/wayland-0")
    os.environ.setdefault("GDK_BACKEND", "wayland")
elif os.path.exists("/mnt/wslg/runtime-dir/wayland-0"):
    _xdg = os.environ.get("XDG_RUNTIME_DIR", "")
    if not (_xdg and os.path.exists(os.path.join(_xdg, "wayland-0"))):
        os.environ["WAYLAND_DISPLAY"] = "/mnt/wslg/runtime-dir/wayland-0"
    os.environ.setdefault("GDK_BACKEND", "wayland")

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk


class ElevationDialog(Gtk.Dialog):
    """Modal password prompt for explicit administrator elevation."""

    def __init__(self, parent: Gtk.Window | None, target_label: str, command: str = ""):
        super().__init__(title="Administrator Privileges Required", transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, "Authorize", Gtk.ResponseType.OK)
        self.set_default_response(Gtk.ResponseType.OK)
        self.set_default_size(420, 175)
        self.set_border_width(14)

        box = self.get_content_area()
        box.set_spacing(10)

        msg = Gtk.Label(xalign=0)
        msg.set_line_wrap(True)
        msg.set_markup(f"<b>{target_label}</b> requests administrator privileges (sudo).")
        box.pack_start(msg, False, False, 0)

        if command:
            cmd_lbl = Gtk.Label(label=f"Command: {command}", xalign=0)
            cmd_lbl.set_ellipsize(3)
            box.pack_start(cmd_lbl, False, False, 0)

        self.entry = Gtk.Entry()
        self.entry.set_visibility(False)
        self.entry.set_activates_default(True)
        self.entry.set_placeholder_text("Enter your sudo password")
        box.pack_start(self.entry, False, False, 0)
        self.show_all()

    def get_password(self) -> str:
        return self.entry.get_text()


def prompt_for_password(parent: Gtk.Window | None, target_label: str, command: str = "") -> str | None:
    """Show the GTK elevation dialog and return the entered password, or None if cancelled."""
    dlg = ElevationDialog(parent, target_label, command)
    resp = dlg.run()
    pw = dlg.get_password() if resp == Gtk.ResponseType.OK else None
    dlg.destroy()
    return pw if pw else None


def main() -> int:
    prompt_text = " ".join(sys.argv[1:]).strip() or "Application"
    pw = prompt_for_password(None, prompt_text)
    if pw is None:
        return 1
    sys.stdout.write(pw + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
