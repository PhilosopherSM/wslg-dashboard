"""Scalable Fluent Light & Raycast Dark CSS themes for WSLg Dashboard."""

from __future__ import annotations

_LIGHT = {
    "bg": "#f2f4f8",
    "fg": "#0f172a",
    "hdr_bg": "#ffffff",
    "hdr_border": "#e2e8f0",
    "sub": "#475569",
    "side_bg": "#e9edf4",
    "side_border": "#d5dce8",
    "target_fg": "#334155",
    "target_hover": "#dde3ee",
    "active_bg": "#2563eb",
    "active_border": "#1d4ed8",
    "input_bg": "#ffffff",
    "input_border": "#cbd5e1",
    "tile_bg": "#ffffff",
    "tile_fg": "#0f172a",
    "tile_border": "#d5dce8",
    "tile_hover_bg": "#eff6ff",
    "tile_hover_border": "#3b82f6",
    "add_bg": "#f8fafc",
    "add_border": "#cbd5e1",
    "icon_hover": "#e2e8f0",
}

_DARK = {
    "bg": "#0b0d12",
    "fg": "#f1f5f9",
    "hdr_bg": "#11151d",
    "hdr_border": "#222836",
    "sub": "#94a3b8",
    "side_bg": "#11151d",
    "side_border": "#222836",
    "target_fg": "#e2e8f0",
    "target_hover": "#1b2130",
    "active_bg": "#2563eb",
    "active_border": "#3b82f6",
    "input_bg": "#151a24",
    "input_border": "#2b3346",
    "tile_bg": "#161b26",
    "tile_fg": "#f1f5f9",
    "tile_border": "#283044",
    "tile_hover_bg": "#1e2638",
    "tile_hover_border": "#3b82f6",
    "add_bg": "#121620",
    "add_border": "#333d54",
    "icon_hover": "#1e2433",
}


def build_css(theme: str = "light", scale: float = 1.15) -> bytes:
    """Build crisp, scaled CSS without text-shadow ghosting or slow Cairo blurs."""
    p = _DARK if theme == "dark" else _LIGHT
    s = max(0.85, min(1.5, float(scale)))
    title_px = round(15 * s)
    sub_px = round(12 * s)
    body_px = round(13.5 * s)
    side_hdr_px = round(11.5 * s)
    toast_px = round(12 * s)
    tile_w = round(120 * s)
    tile_h = round(94 * s)

    css = f"""
window, button, label, headerbar, entry {{
    text-shadow: none;
    -gtk-icon-shadow: none;
}}
decoration {{
    border-radius: 12px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22), 0 0 0 1px {p['hdr_border']};
}}
window, window.csd, dialog, messagedialog {{
    background-color: {p['bg']};
    color: {p['fg']};
    font-size: {body_px}px;
    border-radius: 0 0 12px 12px;
}}
dialog box, dialog grid, dialog label {{
    color: {p['fg']};
}}
dialog button, combobox button {{
    background-image: none;
    background-color: {p['tile_bg']};
    color: {p['fg']};
    border: 1px solid {p['input_border']};
    border-radius: 8px;
    box-shadow: none;
}}
dialog button:hover, combobox button:hover {{
    background-color: {p['tile_hover_bg']};
    border-color: {p['tile_hover_border']};
}}
menu, .menu, .context-menu, popover {{
    background-color: {p['tile_bg']};
    color: {p['fg']};
    border: 1px solid {p['input_border']};
    border-radius: 10px;
    padding: 4px;
}}
menu menuitem, .menu menuitem {{
    color: {p['fg']};
    padding: 6px 12px;
    border-radius: 6px;
}}
menu menuitem label, .menu menuitem label {{
    color: {p['fg']};
}}
menu menuitem:hover, .menu menuitem:hover {{
    background-color: {p['active_bg']};
    color: #ffffff;
}}
menu menuitem:hover label, .menu menuitem:hover label {{
    color: #ffffff;
}}
separator {{
    background-color: {p['hdr_border']};
}}
tooltip, tooltip.background {{
    background-color: {p['tile_bg']};
    color: {p['fg']};
    border: 1px solid {p['input_border']};
    border-radius: 8px;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.14);
}}
tooltip decoration {{
    border-radius: 8px;
    box-shadow: none;
    border: none;
}}
tooltip > box {{
    background-color: transparent;
    padding: 4px 10px;
}}
tooltip label {{
    color: {p['fg']};
    font-size: {toast_px}px;
    text-shadow: none;
}}
headerbar {{
    background-image: none;
    background-color: {p['hdr_bg']};
    color: {p['fg']};
    border-bottom: 1px solid {p['hdr_border']};
    border-radius: 12px 12px 0 0;
    box-shadow: none;
    padding: 6px 12px;
}}
headerbar .title {{
    font-weight: 700;
    font-size: {title_px}px;
    color: {p['fg']};
}}
headerbar .subtitle {{
    font-size: {sub_px}px;
    color: {p['sub']};
}}
.sidebar {{
    background-color: {p['side_bg']};
    border-right: 1px solid {p['side_border']};
    padding: 12px 10px;
}}
.sidebar-heading {{
    font-size: {side_hdr_px}px;
    font-weight: 700;
    letter-spacing: 0.8px;
    color: {p['sub']};
    padding: 4px 8px;
}}
.target-btn {{
    background-image: none;
    background-color: transparent;
    color: {p['target_fg']};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 8px 12px;
    font-size: {body_px}px;
    box-shadow: none;
}}
.target-btn:hover {{
    background-color: {p['target_hover']};
}}
.target-btn-active {{
    background-image: none;
    background-color: {p['active_bg']};
    color: #ffffff;
    border: 1px solid {p['active_border']};
    border-radius: 9px;
    padding: 8px 12px;
    font-size: {body_px}px;
    font-weight: 600;
    box-shadow: none;
}}
.search-entry {{
    background-color: {p['input_bg']};
    color: {p['fg']};
    border: 1px solid {p['input_border']};
    border-radius: 10px;
    padding: 9px 12px;
    font-size: {body_px}px;
    box-shadow: none;
}}
.search-entry:focus {{
    border-color: #2563eb;
}}
.app-tile {{
    background-image: none;
    background-color: {p['tile_bg']};
    color: {p['tile_fg']};
    border: 1px solid {p['tile_border']};
    border-radius: 12px;
    padding: 12px 8px;
    min-width: {tile_w}px;
    min-height: {tile_h}px;
    font-size: {body_px}px;
    box-shadow: none;
}}
.app-tile:hover {{
    background-color: {p['tile_hover_bg']};
    border-color: {p['tile_hover_border']};
}}
.app-tile-pinned {{
    border: 1.5px solid #2563eb;
}}
.add-tile {{
    background-image: none;
    background-color: {p['add_bg']};
    color: {p['sub']};
    border: 1.5px dashed {p['add_border']};
    border-radius: 12px;
    padding: 12px 8px;
    min-width: {tile_w}px;
    min-height: {tile_h}px;
    font-size: {body_px}px;
    box-shadow: none;
}}
.add-tile:hover {{
    background-color: {p['tile_hover_bg']};
    color: #2563eb;
    border-color: #3b82f6;
}}
.icon-btn {{
    background-image: none;
    background-color: transparent;
    color: {p['sub']};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px 9px;
    font-weight: 700;
    font-size: {sub_px}px;
    box-shadow: none;
}}
.icon-btn:hover {{
    background-color: {p['icon_hover']};
    color: {p['fg']};
}}
.primary-btn {{
    background-image: none;
    background-color: #10b981;
    color: #ffffff;
    border: 1px solid #059669;
    border-radius: 10px;
    padding: 9px 14px;
    font-size: {body_px}px;
    font-weight: 700;
    box-shadow: none;
}}
.primary-btn:hover {{
    background-color: #059669;
}}
.action-btn {{
    background-image: none;
    background-color: {p['tile_bg']};
    color: {p['fg']};
    border: 1px solid {p['input_border']};
    border-radius: 9px;
    padding: 8px 12px;
    font-size: {body_px}px;
    font-weight: 600;
    box-shadow: none;
}}
.action-btn:hover {{
    background-color: {p['tile_hover_bg']};
    border-color: #3b82f6;
}}
.segmented-box {{
    background-color: {p['side_bg']};
    border: 1px solid {p['input_border']};
    border-radius: 10px;
    padding: 3px;
}}
.seg-btn {{
    background-image: none;
    background-color: transparent;
    color: {p['sub']};
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 12px;
    font-size: {sub_px}px;
    font-weight: 600;
    box-shadow: none;
}}
.seg-btn:hover {{
    color: {p['fg']};
}}
.seg-btn-active {{
    background-image: none;
    background-color: {p['tile_bg']};
    color: {p['fg']};
    border: 1px solid {p['input_border']};
    border-radius: 7px;
    padding: 5px 12px;
    font-size: {sub_px}px;
    font-weight: 700;
    box-shadow: none;
}}
.env-badge-host {{
    font-size: {sub_px}px;
    font-weight: 700;
    color: #1d4ed8;
    background-color: #dbeafe;
    border: 1px solid #93c5fd;
    border-radius: 10px;
    padding: 3px 10px;
}}
.env-badge-docker {{
    font-size: {sub_px}px;
    font-weight: 700;
    color: #065f46;
    background-color: #d1fae5;
    border: 1px solid #6ee7b7;
    border-radius: 10px;
    padding: 3px 10px;
}}
.toast-label {{
    font-size: {toast_px}px;
    color: {p['sub']};
}}
"""
    return css.encode("utf-8")


LIGHT_CSS = build_css("light", 1.15)
DARK_CSS = build_css("dark", 1.15)
DASHBOARD_CSS = LIGHT_CSS
