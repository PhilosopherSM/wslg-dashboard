"""Preferences and About dialogs for WSLg Dashboard."""

from __future__ import annotations

import pathlib
import threading
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk

from . import __version__
from .i18n import Translator, available_locales
from .updater import REPO_URL, check_latest_release

ASSETS_DIR = pathlib.Path(__file__).resolve().parent.parent / "assets"


class PreferencesDialog(Gtk.Dialog):
    """Preferences window for Language, Appearance, and UI Scale (updates live on language change)."""

    def __init__(
        self,
        parent: Gtk.Window,
        tr: Translator,
        theme_name: str,
        ui_scale: float,
        on_language_change: Callable[[str], None],
        on_theme_change: Callable[[str], None],
        on_scale_delta: Callable[[float], float],
        on_scale_reset: Callable[[], float],
    ):
        super().__init__(title=tr.t("prefs_title"), transient_for=parent, flags=0)
        self.tr = tr
        self._on_language_change = on_language_change
        self._on_theme_change = on_theme_change
        self._theme_name = theme_name
        self._updating_theme_combo = False

        self.btn_close = self.add_button(tr.t("dlg_close"), Gtk.ResponseType.CLOSE)
        self.set_default_size(400, -1)
        self.set_resizable(False)

        box = self.get_content_area()
        box.set_spacing(14)
        box.set_border_width(18)

        grid = Gtk.Grid(column_spacing=16, row_spacing=12)

        # Language row
        self.lbl_lang = Gtk.Label(label=tr.t("prefs_language"), xalign=0)
        self.combo_lang = Gtk.ComboBoxText()
        locales = available_locales()
        active_idx = 0
        for idx, (code, name) in enumerate(locales):
            self.combo_lang.append(code, name)
            if code == tr.lang:
                active_idx = idx
        self.combo_lang.set_active(active_idx)
        self.combo_lang.connect("changed", self._handle_language_changed)
        grid.attach(self.lbl_lang, 0, 0, 1, 1)
        grid.attach(self.combo_lang, 1, 0, 1, 1)

        # Theme row
        self.lbl_theme = Gtk.Label(label=tr.t("prefs_theme"), xalign=0)
        self.combo_theme = Gtk.ComboBoxText()
        self._populate_theme_combo()
        self.combo_theme.connect("changed", self._handle_theme_changed)
        grid.attach(self.lbl_theme, 0, 1, 1, 1)
        grid.attach(self.combo_theme, 1, 1, 1, 1)

        # Scale row
        self.lbl_scale = Gtk.Label(label=tr.t("prefs_scale"), xalign=0)
        scale_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_pct = Gtk.Label(label=f"{round(ui_scale * 100)}%")
        lbl_pct.set_width_chars(5)

        btn_minus = Gtk.Button(label="−")
        btn_minus.connect("clicked", lambda _: lbl_pct.set_text(f"{round(on_scale_delta(-0.15) * 100)}%"))
        btn_plus = Gtk.Button(label="+")
        btn_plus.connect("clicked", lambda _: lbl_pct.set_text(f"{round(on_scale_delta(0.15) * 100)}%"))
        self.btn_reset = Gtk.Button(label=tr.t("prefs_scale_reset"))
        self.btn_reset.connect("clicked", lambda _: lbl_pct.set_text(f"{round(on_scale_reset() * 100)}%"))

        scale_box.pack_start(btn_minus, False, False, 0)
        scale_box.pack_start(lbl_pct, False, False, 2)
        scale_box.pack_start(btn_plus, False, False, 0)
        scale_box.pack_start(self.btn_reset, False, False, 4)
        grid.attach(self.lbl_scale, 0, 2, 1, 1)
        grid.attach(scale_box, 1, 2, 1, 1)

        box.pack_start(grid, True, True, 0)
        self.show_all()

    def _populate_theme_combo(self) -> None:
        self._updating_theme_combo = True
        self.combo_theme.remove_all()
        self.combo_theme.append("light", self.tr.t("prefs_theme_light"))
        self.combo_theme.append("dark", self.tr.t("prefs_theme_dark"))
        self.combo_theme.set_active_id(self._theme_name)
        self._updating_theme_combo = False

    def _handle_theme_changed(self, cb: Gtk.ComboBoxText) -> None:
        if self._updating_theme_combo:
            return
        val = cb.get_active_id() or "light"
        self._theme_name = val
        self._on_theme_change(val)

    def _handle_language_changed(self, cb: Gtk.ComboBoxText) -> None:
        lang = cb.get_active_id() or "en"
        self._on_language_change(lang)
        self._retranslate()

    def _retranslate(self) -> None:
        self.set_title(self.tr.t("prefs_title"))
        self.lbl_lang.set_text(self.tr.t("prefs_language"))
        self.lbl_theme.set_text(self.tr.t("prefs_theme"))
        self.lbl_scale.set_text(self.tr.t("prefs_scale"))
        self.btn_reset.set_label(self.tr.t("prefs_scale_reset"))
        self.btn_close.set_label(self.tr.t("dlg_close"))
        self._populate_theme_combo()


class AboutDialog(Gtk.Dialog):
    """Information & About dialog with license, author, GitHub link, and update check."""

    def __init__(self, parent: Gtk.Window, tr: Translator):
        super().__init__(title=tr.t("about_title"), transient_for=parent, flags=0)
        self.tr = tr
        self.add_button(tr.t("dlg_close"), Gtk.ResponseType.CLOSE)
        self.set_default_size(430, -1)
        self.set_resizable(False)

        box = self.get_content_area()
        box.set_spacing(12)
        box.set_border_width(20)

        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hdr.set_halign(Gtk.Align.CENTER)
        svg_path = ASSETS_DIR / "wslg-dashboard.svg"
        if svg_path.is_file():
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(svg_path), 64, 64, True)
                hdr.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
            except Exception:
                pass
        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>WSLg Dashboard</span>")
        hdr.pack_start(title, False, False, 0)

        tagline = Gtk.Label(label=tr.t("about_tagline"))
        tagline.set_line_wrap(True)
        tagline.set_justify(Gtk.Justification.CENTER)
        tagline.get_style_context().add_class("toast-label")
        hdr.pack_start(tagline, False, False, 0)
        box.pack_start(hdr, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 2)

        grid = Gtk.Grid(column_spacing=16, row_spacing=8)
        rows: list[tuple[str, Gtk.Widget]] = [
            (tr.t("about_version"), Gtk.Label(label=f"v{__version__}", xalign=0)),
            (tr.t("about_author"), Gtk.Label(label="PhilosopherSM", xalign=0)),
            (tr.t("about_license"), Gtk.Label(label="GNU GPL v3.0", xalign=0)),
            (tr.t("about_repo"), Gtk.LinkButton.new_with_label(REPO_URL, "PhilosopherSM/wslg-dashboard")),
        ]
        for idx, (k, widget) in enumerate(rows):
            kl = Gtk.Label(xalign=0)
            kl.set_markup(f"<b>{GLib.markup_escape_text(k)}</b>")
            if isinstance(widget, Gtk.LinkButton):
                widget.set_halign(Gtk.Align.START)
            grid.attach(kl, 0, idx, 1, 1)
            grid.attach(widget, 1, idx, 1, 1)
        box.pack_start(grid, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 2)

        upd_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_check = Gtk.Button(label=tr.t("about_check_updates"))
        self.btn_check.connect("clicked", self._on_check_updates)
        self.lbl_status = Gtk.Label(label="", xalign=0)
        self.lbl_status.set_line_wrap(True)
        self.lbl_status.set_selectable(True)
        self.lbl_status.get_style_context().add_class("toast-label")
        upd_box.pack_start(self.btn_check, False, False, 0)
        upd_box.pack_start(self.lbl_status, True, True, 0)
        box.pack_start(upd_box, False, False, 0)

        self.show_all()

    def _on_check_updates(self, _btn: Gtk.Button) -> None:
        self.btn_check.set_sensitive(False)
        self.lbl_status.set_text(self.tr.t("about_checking"))

        def worker() -> None:
            status, latest, _url = check_latest_release(__version__)
            if status == "update_available":
                msg = self.tr.t("about_update_available", latest=latest)
            elif status == "up_to_date":
                msg = self.tr.t("about_up_to_date", version=__version__)
            else:
                msg = self.tr.t("about_update_error")

            def apply() -> bool:
                self.lbl_status.set_text(msg)
                self.btn_check.set_sensitive(True)
                return False

            GLib.idle_add(apply)

        threading.Thread(target=worker, daemon=True).start()
