#!/usr/bin/env python3
"""WSLg Dashboard - Native Wayland Home Screen & App Library for WSLg and Docker."""

from __future__ import annotations

import json
import os
import pathlib
import sys
import threading
from typing import Any

if os.path.exists("/display/wayland-0"):
    os.environ.setdefault("WAYLAND_DISPLAY", "/display/wayland-0")
    os.environ.setdefault("GDK_BACKEND", "wayland")
elif os.path.exists("/mnt/wslg/runtime-dir/wayland-0"):
    _xdg = os.environ.get("XDG_RUNTIME_DIR", "")
    if not (_xdg and os.path.exists(os.path.join(_xdg, "wayland-0"))):
        os.environ["WAYLAND_DISPLAY"] = "/mnt/wslg/runtime-dir/wayland-0"
    os.environ.setdefault("GDK_BACKEND", "wayland")
os.environ.setdefault("GTK_THEME", "Adwaita")

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

if __package__ in (None, ""):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.askpass import prompt_for_password
from app.config import load_config, save_config
from app.desktop_scan import scan_desktop_apps
from app.dialogs import AboutDialog, PreferencesDialog
from app.docker_spaces import DockerEvents, discover_gui_containers, list_gui_containers, scan_container_desktop_apps
from app.env_detect import detect_environment
from app.i18n import Translator
from app.icon_sync import sync_container_icons, taskbar_command
from app.launcher import launch_app, launch_app_elevated
from app.single_instance import acquire_single_instance
from app.styles import build_css

_ICON_THEMES_CACHE: list[Gtk.IconTheme] | None = None
_PIXBUF_CACHE: dict[tuple[str, int], GdkPixbuf.Pixbuf] = {}
_PIXMAP_DIRS = (
    pathlib.Path.home() / ".local" / "share" / "icons",
    pathlib.Path("/usr/local/share/claude-one-exit/icons"),
    pathlib.Path("/usr/share/pixmaps"),
    pathlib.Path("/usr/local/share/pixmaps"),
)
_ICON_ALIASES = {
    "claude-desktop": "com.anthropic.Claude",
    "org.xfce.thunar": "system-file-manager",
}


def _get_icon_themes() -> list[Gtk.IconTheme]:
    global _ICON_THEMES_CACHE
    if _ICON_THEMES_CACHE is not None:
        return _ICON_THEMES_CACHE
    themes: list[Gtk.IconTheme] = [Gtk.IconTheme.get_default()]
    for name in ("Yaru", "Humanity", "Adwaita", "hicolor"):
        if os.path.isdir(f"/usr/share/icons/{name}"):
            t = Gtk.IconTheme.new()
            t.set_custom_theme(name)
            themes.append(t)
    _ICON_THEMES_CACHE = themes
    return themes


def make_icon_widget(icon_spec: str, size: int = 44) -> Gtk.Image:
    """Resolve an icon from cache, file path, icon themes, or pixmap directories."""
    cache_key = (icon_spec, size)
    cached = _PIXBUF_CACHE.get(cache_key)
    if cached is not None:
        return Gtk.Image.new_from_pixbuf(cached)

    if icon_spec and os.path.isfile(icon_spec):
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_spec, size, size, True)
            _PIXBUF_CACHE[cache_key] = pb
            return Gtk.Image.new_from_pixbuf(pb)
        except Exception:
            pass

    candidates = [icon_spec] if icon_spec else []
    if icon_spec in _ICON_ALIASES:
        candidates.append(_ICON_ALIASES[icon_spec])

    for name in candidates:
        for theme in _get_icon_themes():
            if theme.has_icon(name):
                try:
                    pb = theme.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
                    _PIXBUF_CACHE[cache_key] = pb
                    return Gtk.Image.new_from_pixbuf(pb)
                except Exception:
                    pass
        for pdir in _PIXMAP_DIRS:
            for ext in ("", ".svg", ".png", ".xpm"):
                candidate = pdir / f"{name}{ext}"
                if candidate.is_file():
                    try:
                        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate), size, size, True)
                        _PIXBUF_CACHE[cache_key] = pb
                        return Gtk.Image.new_from_pixbuf(pb)
                    except Exception:
                        pass

    theme = Gtk.IconTheme.get_default()
    if theme.has_icon("application-x-executable"):
        try:
            pb = theme.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
            _PIXBUF_CACHE[cache_key] = pb
            return Gtk.Image.new_from_pixbuf(pb)
        except Exception:
            pass
    return Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)


class AddAppDialog(Gtk.Dialog):
    """Modal dialog for adding a custom application tile."""

    def __init__(self, parent: Gtk.Window):
        super().__init__(title="Add Custom App", transient_for=parent, flags=0)
        self.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, "Add", Gtk.ResponseType.OK)
        self.set_default_size(400, 220)
        self.set_border_width(12)

        grid = Gtk.Grid(column_spacing=10, row_spacing=10)
        self.get_content_area().add(grid)

        grid.attach(Gtk.Label(label="Name:", xalign=0), 0, 0, 1, 1)
        self.entry_name = Gtk.Entry(hexpand=True)
        self.entry_name.set_placeholder_text("e.g. Firefox")
        grid.attach(self.entry_name, 1, 0, 1, 1)

        grid.attach(Gtk.Label(label="Command:", xalign=0), 0, 1, 1, 1)
        self.entry_cmd = Gtk.Entry(hexpand=True)
        self.entry_cmd.set_placeholder_text("e.g. firefox, thunar, code")
        grid.attach(self.entry_cmd, 1, 1, 1, 1)

        grid.attach(Gtk.Label(label="Icon:", xalign=0), 0, 2, 1, 1)
        self.entry_icon = Gtk.Entry(hexpand=True)
        self.entry_icon.set_placeholder_text("Theme icon name or .png/.svg path (optional)")
        grid.attach(self.entry_icon, 1, 2, 1, 1)

        self.chk_term = Gtk.CheckButton(label="Run inside terminal")
        grid.attach(self.chk_term, 1, 3, 1, 1)
        self.show_all()

    def get_app(self) -> dict[str, Any] | None:
        name = self.entry_name.get_text().strip()
        cmd = self.entry_cmd.get_text().strip()
        if not name or not cmd:
            return None
        slug = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "custom"
        return {
            "id": f"custom:{slug}",
            "name": name,
            "command": cmd,
            "icon": self.entry_icon.get_text().strip(),
            "terminal": self.chk_term.get_active(),
            "source": "custom",
        }


class DashboardWindow(Gtk.Window):
    """Apple-style Home Screen + App Library with top-left Space Switcher (Docker / Host)."""

    def __init__(self, cfg: dict[str, Any]):
        self.env_info = detect_environment()
        base_title = cfg.get("title", "WSLg Dashboard")
        super().__init__(title=base_title)
        self.cfg = cfg

        self.tr = Translator(str(cfg.get("language") or "en"))
        self.ui_scale: float = float(cfg.get("ui_scale", 1.15))
        self.theme_name: str = "dark" if cfg.get("theme") == "dark" else "light"
        self.view_mode: str = "home"  # "home" | "library"
        self.spaces: list[dict[str, str]] = []
        self.current_space: dict[str, str] = {
            "id": "host",
            "container": "",
            "label": str(self.env_info["badge"]),
            "badge": str(self.env_info["badge"]),
        }
        self.apps: list[dict[str, Any]] = []

        self.set_default_size(round(580 * self.ui_scale), round(500 * self.ui_scale))
        self.set_position(Gtk.WindowPosition.CENTER)

        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        # Native CSD HeaderBar with top-left Space Switcher dropdown
        self.headerbar = Gtk.HeaderBar()
        self.headerbar.set_show_close_button(True)
        self.headerbar.set_title(base_title)
        self.headerbar.set_subtitle("Home")

        self.space_btn = Gtk.MenuButton()
        self.space_label = Gtk.Label(label=str(self.env_info["badge"]))
        self.space_btn.add(self.space_label)
        self.space_btn.set_tooltip_text("Switch workspace (Docker containers / Host)")
        self.headerbar.pack_start(self.space_btn)

        # Right-side HeaderBar: Dark/Light toggle + Settings menu (☰) — title stays centered & untruncated
        self.menu_btn = Gtk.MenuButton()
        self.menu_btn.set_image(Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.BUTTON))
        self.menu_btn.set_tooltip_text(self.tr.t("tooltip_menu"))
        self.menu_btn.get_style_context().add_class("icon-btn")
        self.menu_btn.set_popup(self._build_settings_menu())
        self.headerbar.pack_end(self.menu_btn)

        self.theme_btn = Gtk.Button.new_from_icon_name(
            "weather-clear-night-symbolic" if self.theme_name == "light" else "display-brightness-symbolic",
            Gtk.IconSize.BUTTON,
        )
        self.theme_btn.set_tooltip_text(self.tr.t("tooltip_theme"))
        self.theme_btn.get_style_context().add_class("icon-btn")
        self.theme_btn.connect("clicked", self.on_toggle_theme)
        self.headerbar.pack_end(self.theme_btn)

        self.set_titlebar(self.headerbar)
        self._apply_theme(self.theme_name)

        pane = self._build_main_pane()
        self.add(pane)

        self.connect("key-press-event", self.on_key_press)
        self._monitors: list[Gio.FileMonitor] = []
        self._debounce_id: int | None = None
        self._closing = False
        self._scan_busy = self._scan_pending = self._scan_notify = False
        self._docker_events = None
        self._refresh_spaces(initial=True)
        self.rebuild_view()
        self._start_event_watchers()
        self.connect('destroy', self._stop_event_watchers)
        if not self.env_info['in_container']:
            self.connect('focus-in-event', self._on_focus)

    def _build_main_pane(self) -> Gtk.Box:
        pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        pane.set_border_width(14)

        # Search + quick action toolbar (All Apps, A-, A+) — keeps top title bar spacious
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text(self.tr.t("search_placeholder"))
        self.search.get_style_context().add_class("search-entry")
        self.search.connect("search-changed", lambda _: self.rebuild_view())
        toolbar.pack_start(self.search, True, True, 0)

        seg_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        seg_box.get_style_context().add_class("segmented-box")
        self.btn_tab_home = Gtk.Button(label=self.tr.t("tab_home"))
        self.btn_tab_home.get_style_context().add_class("seg-btn-active")
        self.btn_tab_home.connect("clicked", lambda _: self.set_view_mode("home"))
        seg_box.pack_start(self.btn_tab_home, False, False, 0)

        self.btn_tab_all = Gtk.Button(label=self.tr.t("tab_all_apps"))
        self.btn_tab_all.get_style_context().add_class("seg-btn")
        self.btn_tab_all.connect("clicked", lambda _: self.set_view_mode("library"))
        seg_box.pack_start(self.btn_tab_all, False, False, 0)
        toolbar.pack_start(seg_box, False, False, 0)

        btn_zoom_out = Gtk.Button.new_from_icon_name("zoom-out-symbolic", Gtk.IconSize.BUTTON)
        btn_zoom_out.set_tooltip_text(self.tr.t("tooltip_zoom_out"))
        btn_zoom_out.get_style_context().add_class("action-btn")
        btn_zoom_out.connect("clicked", lambda _: self.adjust_scale(-0.15))
        toolbar.pack_start(btn_zoom_out, False, False, 0)

        btn_zoom_in = Gtk.Button.new_from_icon_name("zoom-in-symbolic", Gtk.IconSize.BUTTON)
        btn_zoom_in.set_tooltip_text(self.tr.t("tooltip_zoom_in"))
        btn_zoom_in.get_style_context().add_class("action-btn")
        btn_zoom_in.connect("clicked", lambda _: self.adjust_scale(0.15))
        toolbar.pack_start(btn_zoom_in, False, False, 0)
        pane.pack_start(toolbar, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.stack.set_transition_duration(0)

        # Page 1: Curated Home Grid
        home_scroll = Gtk.ScrolledWindow()
        home_scroll.set_overlay_scrolling(False)
        home_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.flow = Gtk.FlowBox()
        self.flow.set_margin_end(8)
        self.flow.set_homogeneous(True)
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_max_children_per_line(4)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_row_spacing(10)
        self.flow.set_column_spacing(10)
        home_scroll.add(self.flow)
        self.stack.add_named(home_scroll, "home")

        # Page 2: Apple-style A–Z App Library
        lib_scroll = Gtk.ScrolledWindow()
        lib_scroll.set_overlay_scrolling(False)
        lib_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.lib_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.lib_box.set_margin_end(8)
        lib_scroll.add(self.lib_box)
        self.stack.add_named(lib_scroll, "library")

        pane.pack_start(self.stack, True, True, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.toast = Gtk.Label(label=self.tr.t("toast_default"), xalign=0)
        self.toast.set_ellipsize(3)
        self.toast.get_style_context().add_class("toast-label")
        footer.pack_start(self.toast, True, True, 0)
        pane.pack_start(footer, False, False, 0)

        self._toast_timer_id: int | None = None
        return pane

    def _refresh_spaces(self, initial: bool = False, snapshot=None) -> None:
        """Discover available GUI Docker containers (when running on host) and build space menu."""
        if self.env_info["in_container"]:
            self.spaces = [{
                "id": f"docker:{os.environ.get('WSLG_DASHBOARD_ENV', 'Workspace')}",
                "container": "",
                "label": str(self.env_info["badge"]),
                "badge": str(self.env_info["badge"]),
            }]
            self.current_space = self.spaces[0]
            self.space_btn.set_sensitive(False)
        else:
            docker_spaces = list_gui_containers() if snapshot is None else snapshot
            host_space = {
                "id": "host",
                "container": "",
                "label": str(self.env_info["badge"]),
                "badge": str(self.env_info["badge"]),
            }
            self.spaces = docker_spaces + [host_space]
            if initial:
                self.current_space = docker_spaces[0] if docker_spaces else host_space
            else:
                still_exists = next((s for s in self.spaces if s["id"] == self.current_space["id"]), None)
                self.current_space = still_exists or (docker_spaces[0] if docker_spaces else host_space)

            self._build_space_menu()

        self._update_space_badge()
        self._load_space_apps()

    def _build_space_menu(self) -> None:
        menu = self.space_btn.get_popup() or Gtk.Menu()
        for child in menu.get_children():
            menu.remove(child)
        if self.spaces:
            for sp in self.spaces:
                prefix = "● " if sp["id"] == self.current_space["id"] else "   "
                mi = Gtk.MenuItem(label=f"{prefix}{sp['badge']}")
                mi.connect("activate", lambda _m, s=sp: self.select_space(s))
                menu.append(mi)
            menu.append(Gtk.SeparatorMenuItem())
        rescan = Gtk.MenuItem(label=self.tr.t('menu_rescan'))
        rescan.connect('activate', self.on_rescan)
        menu.append(rescan)
        menu.show_all()
        if self.space_btn.get_popup() is None:
            self.space_btn.set_popup(menu)
        self.space_btn.set_sensitive(True)

    def _update_space_badge(self) -> None:
        is_docker = self.current_space["badge"].startswith("DOCKER")
        arrow = " ▾" if not self.env_info["in_container"] else ""
        self.space_label.set_text(self.current_space["badge"] + arrow)
        sc = self.space_btn.get_style_context()
        sc.remove_class("env-badge-docker")
        sc.remove_class("env-badge-host")
        sc.add_class("env-badge-docker" if is_docker else "env-badge-host")

    def _load_space_apps(self) -> None:
        container = self.current_space.get("container", "")
        if container:
            self.apps = scan_container_desktop_apps(container)
            # Automatically register 256x256 WSLg taskbar icons for any newly installed container apps
            threading.Thread(target=sync_container_icons, args=(container, list(self.apps)), daemon=True).start()
        else:
            raw = scan_desktop_apps()
            # On host, hide legacy Docker wrapper .desktop entries & auto-synced container entries
            if not self.env_info["in_container"]:
                self.apps = [
                    a for a in raw
                    if "Open-Windows-Docker-App.sh" not in a.get("command", "")
                    and "Open-Docker-App.sh" not in a.get("command", "")
                    and not a.get("command", "").startswith("docker exec ")
                ]
            else:
                self.apps = raw

    def select_space(self, space: dict[str, str]) -> None:
        if space not in self.spaces:
            self._schedule_rescan()
            return
        self.current_space = space
        self._build_space_menu()
        self._update_space_badge()
        self._load_space_apps()
        self.rebuild_view()
        self.show_toast(f"Viewing {space['badge']}")

    def _space_home_ids(self) -> list[str]:
        """Return the curated list of app IDs on the Home screen for the current space."""
        sid = self.current_space["id"]
        home_map = self.cfg.setdefault("home_apps", {})
        if sid not in home_map:
            # Show all discovered apps by default; users curate Home via right-click or All Apps.
            home_map[sid] = [a["id"] for a in self.apps]
        return home_map[sid]

    def all_space_apps(self) -> list[dict[str, Any]]:
        custom = [
            a for a in (self.cfg.get("custom_apps") or [])
            if a.get("space_id", self.current_space["id"]) == self.current_space["id"]
        ]
        combined = list(custom) + list(self.apps)
        combined.sort(key=lambda item: item["name"].lower())
        return combined

    def home_space_apps(self) -> list[dict[str, Any]]:
        home_set = set(self._space_home_ids())
        pinned = set(self.cfg.get("pinned") or [])
        items = [a for a in self.all_space_apps() if a["id"] in home_set or a.get("source") == "custom"]
        items.sort(key=lambda item: (0 if item["id"] in pinned else 1, item["name"].lower()))
        return items

    def _apply_theme(self, theme_name: str) -> None:
        is_dark = theme_name == "dark"
        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property("gtk-application-prefer-dark-theme", is_dark)
            if os.path.isdir("/usr/share/icons/Yaru"):
                settings.set_property("gtk-icon-theme-name", "Yaru")
        self.css_provider.load_from_data(build_css(theme_name, self.ui_scale))

    def adjust_scale(self, delta: float) -> None:
        new_scale = round(max(0.85, min(1.45, self.ui_scale + delta)), 2)
        if new_scale == self.ui_scale:
            return
        self.ui_scale = new_scale
        self.cfg["ui_scale"] = self.ui_scale
        save_config(self.cfg)
        self._apply_theme(self.theme_name)
        self.rebuild_view()
        self.show_toast(f"UI scale: {int(round(self.ui_scale * 100))}%")

    def _build_settings_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()
        mi_custom = Gtk.MenuItem(label=self.tr.t("menu_custom_cmd"))
        mi_custom.connect("activate", self.on_add_app)
        menu.append(mi_custom)

        mi_rescan = Gtk.MenuItem(label=self.tr.t("menu_rescan"))
        mi_rescan.connect("activate", self.on_rescan)
        menu.append(mi_rescan)

        menu.append(Gtk.SeparatorMenuItem())
        mi_prefs = Gtk.MenuItem(label=self.tr.t("menu_preferences"))
        mi_prefs.connect("activate", self.on_open_preferences)
        menu.append(mi_prefs)

        mi_about = Gtk.MenuItem(label=self.tr.t("menu_about"))
        mi_about.connect("activate", self.on_open_about)
        menu.append(mi_about)
        menu.show_all()
        return menu

    def apply_language(self, lang: str) -> None:
        self.tr.set_language(lang)
        self.cfg["language"] = self.tr.lang
        save_config(self.cfg)
        self.space_btn.set_tooltip_text(self.tr.t("tooltip_space_switcher"))
        if not self.env_info['in_container']:
            self._build_space_menu()
        self.theme_btn.set_tooltip_text(self.tr.t("tooltip_theme"))
        self.menu_btn.set_tooltip_text(self.tr.t("tooltip_menu"))
        self.menu_btn.set_popup(self._build_settings_menu())
        self.search.set_placeholder_text(self.tr.t("search_placeholder"))
        self.btn_tab_home.set_label(self.tr.t("tab_home"))
        self.btn_tab_all.set_label(self.tr.t("tab_all_apps"))
        self.toast.set_text(self.tr.t("toast_default"))
        self.rebuild_view()

    def _set_theme_value(self, theme: str) -> None:
        if theme == self.theme_name:
            return
        self.on_toggle_theme(self.theme_btn)

    def _scale_delta_value(self, delta: float) -> float:
        self.adjust_scale(delta)
        return self.ui_scale

    def _scale_reset_value(self) -> float:
        self.reset_scale()
        return self.ui_scale

    def on_open_preferences(self, _widget: Gtk.Widget) -> None:
        dlg = PreferencesDialog(
            self,
            self.tr,
            self.theme_name,
            self.ui_scale,
            self.apply_language,
            self._set_theme_value,
            self._scale_delta_value,
            self._scale_reset_value,
        )
        dlg.run()
        dlg.destroy()

    def on_open_about(self, _widget: Gtk.Widget) -> None:
        dlg = AboutDialog(self, self.tr)
        dlg.run()
        dlg.destroy()

    def reset_scale(self) -> None:
        self.ui_scale = 1.15
        self.cfg["ui_scale"] = self.ui_scale
        save_config(self.cfg)
        self._apply_theme(self.theme_name)
        self.rebuild_view()
        self.show_toast("UI scale reset to 115%")

    def on_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if event.state & Gdk.ModifierType.CONTROL_MASK:
            if event.keyval in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
                self.adjust_scale(0.15)
                return True
            if event.keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
                self.adjust_scale(-0.15)
                return True
            if event.keyval in (Gdk.KEY_0, Gdk.KEY_KP_0):
                self.reset_scale()
                return True
        return False

    def _schedule_rescan(self) -> None:
        """Debounce interrupt-driven filesystem/Docker events before rescanning."""
        if self._closing or self._debounce_id is not None:
            return
        self._debounce_id = GLib.timeout_add(600, self._run_event_rescan)

    def _on_focus(self, *_args) -> bool:
        if len(self.spaces) <= 1:
            self._schedule_rescan()
        return False

    def _run_event_rescan(self) -> bool:
        self._debounce_id = None
        self._request_scan()
        return False

    def _request_scan(self) -> None:
        if self._closing:
            return
        if self._scan_busy:
            self._scan_pending = True
            return
        self._scan_busy = True
        if self.env_info['in_container']:
            self._finish_scan([])
            return

        def scan():
            GLib.idle_add(self._finish_scan, discover_gui_containers())

        threading.Thread(target=scan, daemon=True).start()

    def _finish_scan(self, snapshot) -> bool:
        self._scan_busy = False
        if self._closing:
            return False
        if self._scan_pending:
            self._scan_pending = False
            self._request_scan()
            return False
        if snapshot is not None:
            self._refresh_spaces(snapshot=snapshot)
            self.rebuild_view()
        if self._scan_notify:
            self._scan_notify = False
            if snapshot is None:
                self.show_toast(self.tr.t('docker_unavailable'))
            else:
                self.show_toast(self.tr.t('toast_scanned', count=len(self.apps), space=self.current_space['badge']))
        return False

    def _stop_event_watchers(self, *_args) -> None:
        self._closing = True
        if self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
            self._debounce_id = None
        for monitor in self._monitors:
            monitor.cancel()
        if self._docker_events:
            self._docker_events.stop()

    def _start_event_watchers(self) -> None:
        """Attach kernel inotify watches on .desktop dirs and a blocking docker events stream (zero polling)."""
        from app.desktop_scan import DESKTOP_DIRS

        for d in DESKTOP_DIRS:
            if d.is_dir():
                try:
                    mon = Gio.File.new_for_path(str(d)).monitor_directory(Gio.FileMonitorFlags.NONE, None)
                    mon.connect("changed", lambda *_args: self._schedule_rescan())
                    self._monitors.append(mon)
                except Exception:
                    pass

        if not self.env_info["in_container"]:
            self._docker_events = DockerEvents(lambda: GLib.idle_add(self._schedule_rescan))
            threading.Thread(target=self._docker_events.run, daemon=True).start()

    def on_toggle_theme(self, _widget: Gtk.Widget) -> None:
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self._apply_theme(self.theme_name)
        icon_name = "weather-clear-night-symbolic" if self.theme_name == "light" else "display-brightness-symbolic"
        self.theme_btn.set_image(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.BUTTON))
        self.cfg["theme"] = self.theme_name
        save_config(self.cfg)

    def _update_subtitle(self) -> None:
        if self.view_mode == "home":
            self.headerbar.set_subtitle(self.tr.t("subtitle_home", count=len(self.home_space_apps())))
        else:
            self.headerbar.set_subtitle(self.tr.t("subtitle_all", count=len(self.all_space_apps())))

    def set_view_mode(self, mode: str) -> None:
        if mode == self.view_mode:
            return
        self.view_mode = mode
        for btn, active in ((self.btn_tab_home, mode == "home"), (self.btn_tab_all, mode == "library")):
            sc = btn.get_style_context()
            sc.remove_class("seg-btn-active" if not active else "seg-btn")
            sc.add_class("seg-btn-active" if active else "seg-btn")
        self.stack.set_visible_child_name(self.view_mode)
        self._update_subtitle()

    def show_toast(self, message: str, auto_clear_sec: int = 3) -> None:
        self.toast.set_text(message)
        if self._toast_timer_id is not None:
            GLib.source_remove(self._toast_timer_id)
            self._toast_timer_id = None
        if auto_clear_sec > 0:
            self._toast_timer_id = GLib.timeout_add_seconds(auto_clear_sec, self._clear_toast)

    def _clear_toast(self) -> bool:
        self._toast_timer_id = None
        self.toast.set_text(self.tr.t("toast_default"))
        return False

    def rebuild_view(self) -> None:
        query = self.search.get_text().strip().lower()
        self._rebuild_home_grid(query)
        self._rebuild_library_list(query)
        self._update_subtitle()

    @staticmethod
    def _matches_query(entry: dict[str, Any], query: str) -> bool:
        if not query:
            return True
        if query in entry["name"].lower():
            return True
        # Also allow matching the executable basename by prefix (e.g. 'kgx' -> Console, 'naut' -> Files)
        # without falsely matching CLI flags like --password-store or --ozone-platform.
        cmd = entry.get("command", "").strip()
        if cmd:
            exe = os.path.basename(cmd.split()[0]).lower()
            if exe.startswith(query):
                return True
        return False

    def _rebuild_home_grid(self, query: str) -> None:
        for child in self.flow.get_children():
            self.flow.remove(child)

        pinned = set(self.cfg.get("pinned") or [])
        icon_px = round(40 * self.ui_scale)
        items = self.home_space_apps()
        self.headerbar.set_subtitle(self.tr.t("subtitle_home", count=len(items)))

        for entry in items:
            if not self._matches_query(entry, query):
                continue
            btn = Gtk.Button()
            sc = btn.get_style_context()
            sc.add_class("app-tile")
            if entry["id"] in pinned:
                sc.add_class("app-tile-pinned")

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            vbox.set_halign(Gtk.Align.CENTER)
            vbox.set_valign(Gtk.Align.CENTER)
            vbox.pack_start(make_icon_widget(entry.get("icon", ""), icon_px), False, False, 0)
            lbl = Gtk.Label(label=entry["name"])
            lbl.set_max_width_chars(15)
            lbl.set_ellipsize(3)
            vbox.pack_start(lbl, False, False, 0)
            btn.add(vbox)
            if entry.get("comment"):
                btn.set_tooltip_text(entry["comment"])
            btn.connect("clicked", self.on_launch_app, entry)
            btn.connect("button-press-event", self.on_right_click, entry)
            self.flow.add(btn)

        self.flow.show_all()

    def _rebuild_library_list(self, query: str) -> None:
        for child in self.lib_box.get_children():
            self.lib_box.remove(child)

        all_apps = self.all_space_apps()
        home_ids = set(self._space_home_ids())
        self.headerbar.set_subtitle(f"All Apps (A–Z) · {len(all_apps)} total")
        icon_px = round(26 * self.ui_scale)

        for entry in all_apps:
            if not self._matches_query(entry, query):
                continue
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.get_style_context().add_class("action-btn")

            launch_btn = Gtk.Button()
            launch_btn.get_style_context().add_class("icon-btn")
            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            hbox.pack_start(make_icon_widget(entry.get("icon", ""), icon_px), False, False, 0)
            lbl = Gtk.Label(label=entry["name"], xalign=0)
            hbox.pack_start(lbl, True, True, 0)
            launch_btn.add(hbox)
            launch_btn.connect("clicked", self.on_launch_app, entry)
            row.pack_start(launch_btn, True, True, 0)

            on_home = entry["id"] in home_ids
            toggle_btn = Gtk.Button(label=self.tr.t("btn_on_home") if on_home else self.tr.t("btn_add_home"))
            toggle_btn.get_style_context().add_class("primary-btn" if on_home else "action-btn")
            toggle_btn.connect("clicked", lambda _b, e=entry, inc=on_home: self.toggle_home_app(e, not inc))
            row.pack_end(toggle_btn, False, False, 0)
            self.lib_box.pack_start(row, False, False, 0)

        self.lib_box.show_all()

    def toggle_home_app(self, entry: dict[str, Any], add: bool) -> None:
        home_ids = self._space_home_ids()
        if add and entry["id"] not in home_ids:
            home_ids.append(entry["id"])
            self.show_toast(self.tr.t("toast_added_home", name=entry["name"]))
        elif not add and entry["id"] in home_ids:
            home_ids.remove(entry["id"])
            self.show_toast(self.tr.t("toast_removed_home", name=entry["name"]))
        save_config(self.cfg)
        self.rebuild_view()

    def on_rescan(self, _btn: Gtk.Button) -> None:
        self._scan_notify = True
        self._request_scan()

    def on_launch_app(self, _btn: Gtk.Button, entry: dict[str, Any]) -> None:
        container = self.current_space.get("container") or None
        self.show_toast(self.tr.t("toast_launching", name=entry["name"]), auto_clear_sec=3)
        threading.Thread(target=launch_app, args=(entry, container), daemon=True).start()

    def on_launch_elevated(self, entry: dict[str, Any]) -> None:
        container = self.current_space.get("container") or None
        pw = prompt_for_password(self, entry["name"], entry.get("command", ""))
        if not pw:
            return
        self.show_toast(self.tr.t("toast_authorizing", name=entry["name"]), auto_clear_sec=4)

        def worker() -> None:
            ok, msg = launch_app_elevated(entry, pw, container=container)
            GLib.idle_add(lambda: (self.show_toast(msg, auto_clear_sec=4), False)[1])

        threading.Thread(target=worker, daemon=True).start()

    def on_add_app(self, _btn: Gtk.Button) -> None:
        dlg = AddAppDialog(self)
        resp = dlg.run()
        new_app = dlg.get_app() if resp == Gtk.ResponseType.OK else None
        dlg.destroy()
        if new_app:
            new_app["space_id"] = self.current_space["id"]
            self.cfg.setdefault("custom_apps", []).append(new_app)
            home_ids = self._space_home_ids()
            if new_app["id"] not in home_ids:
                home_ids.append(new_app["id"])
            save_config(self.cfg)
            self.rebuild_view()
            self.show_toast(self.tr.t("toast_added_custom", name=new_app["name"]))

    def on_right_click(self, _widget: Gtk.Widget, event: Gdk.EventButton, entry: dict[str, Any]) -> bool:
        if event.button != 3:
            return False
        pinned = self.cfg.setdefault("pinned", [])
        menu = Gtk.Menu()
        if entry["id"] in pinned:
            mi = Gtk.MenuItem(label=self.tr.t("ctx_unpin"))
            mi.connect("activate", lambda _: self.toggle_pin(entry["id"], False))
        else:
            mi = Gtk.MenuItem(label=self.tr.t("ctx_pin"))
            mi.connect("activate", lambda _: self.toggle_pin(entry["id"], True))
        menu.append(mi)

        mi_admin = Gtk.MenuItem(label=self.tr.t("ctx_run_admin"))
        mi_admin.connect("activate", lambda _: self.on_launch_elevated(entry))
        menu.append(mi_admin)

        if entry.get("source") == "custom":
            mi_del = Gtk.MenuItem(label=self.tr.t("ctx_remove_custom", name=entry["name"]))
            mi_del.connect("activate", lambda _: self.remove_custom(entry["id"], entry["name"]))
            menu.append(mi_del)
        else:
            mi_rem = Gtk.MenuItem(label=self.tr.t("ctx_remove_home"))
            mi_rem.connect("activate", lambda _: self.toggle_home_app(entry, False))
            menu.append(mi_rem)

        menu.show_all()
        menu.popup_at_pointer(event)
        return True

    def toggle_pin(self, app_id: str, pin: bool) -> None:
        pinned = self.cfg.setdefault("pinned", [])
        if pin and app_id not in pinned:
            pinned.append(app_id)
        elif not pin and app_id in pinned:
            pinned.remove(app_id)
        save_config(self.cfg)
        self.rebuild_view()

    def remove_custom(self, app_id: str, name: str) -> None:
        self.cfg["custom_apps"] = [a for a in self.cfg.get("custom_apps", []) if a["id"] != app_id]
        if app_id in self.cfg.get("pinned", []):
            self.cfg["pinned"].remove(app_id)
        save_config(self.cfg)
        self.rebuild_view()
        self.show_toast(f"Removed '{name}'.")


def run_self_check() -> int:
    cfg = load_config()
    apps = scan_desktop_apps()
    env_info = detect_environment()
    report = {
        "ok": True,
        "title": cfg.get("title"),
        "environment": env_info["badge"],
        "in_container": env_info["in_container"],
        "gui_docker_spaces": len(list_gui_containers()) if not env_info["in_container"] else 0,
        "wayland_display": os.environ.get("WAYLAND_DISPLAY", ""),
        "gdk_backend": os.environ.get("GDK_BACKEND", ""),
        "desktop_apps_found": len(apps),
    }
    print(json.dumps(report, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ['--launch-docker']:
        if len(args) != 3 or not taskbar_command(args[1], args[2]):
            return 2
        container, app_id = args[1:]
        if not any(space['container'] == container for space in list_gui_containers()):
            return 1
        for entry in scan_container_desktop_apps(container):
            if entry['id'] == f'docker:{container}:{app_id}':
                launch_app(entry, container)
                return 0
        return 1
    if "--check" in args:
        return run_self_check()

    cfg = load_config()
    GLib.set_prgname("wslg-dashboard")
    GLib.set_application_name(cfg.get("title", "WSLg Dashboard"))
    lock = acquire_single_instance(cfg.get("title", "WSLg Dashboard"))
    if lock is None:
        return 0
    win = DashboardWindow(cfg)
    for icon_path in (
        pathlib.Path(__file__).resolve().parent.parent / "assets" / "wslg-dashboard.svg",
        pathlib.Path("/usr/share/icons/hicolor/scalable/apps/wslg-dashboard.svg"),
        pathlib.Path.home() / ".local/share/icons/hicolor/scalable/apps/wslg-dashboard.svg",
    ):
        if icon_path.is_file():
            try:
                win.set_icon_from_file(str(icon_path))
                break
            except Exception:
                pass
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
