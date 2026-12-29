#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"

if [[ "${1:-}" == "--uninstall" ]]; then
  rm -f "$BIN_DIR/wslg-dashboard" \
        "$APP_DIR/wslg-dashboard.desktop" \
        "$ICON_DIR/wslg-dashboard.svg"
  echo "Uninstalled wslg-dashboard from $HOME/.local"
  exit 0
fi

PYTHON_BIN="$(command -v python3 || true)"
if [[ -z "$PYTHON_BIN" ]]; then
  echo "Error: python3 not found. Install it first (e.g. sudo apt install python3 python3-gi gir1.2-gtk-3.0)." >&2
  exit 1
fi

if ! "$PYTHON_BIN" -c "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk" >/dev/null 2>&1; then
  echo "Warning: GTK3 Python bindings (python3-gi / gir1.2-gtk-3.0) not detected." >&2
  echo "Install on Ubuntu/Debian: sudo apt update && sudo apt install -y python3-gi gir1.2-gtk-3.0 adwaita-icon-theme" >&2
fi

mkdir -p "$BIN_DIR" "$APP_DIR" "$ICON_DIR"

cat > "$ICON_DIR/wslg-dashboard.svg" << 'EOF'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="14" fill="#14161b"/>
  <rect x="12" y="12" width="17" height="17" rx="4" fill="#34d399"/>
  <rect x="35" y="12" width="17" height="17" rx="4" fill="#60a5fa"/>
  <rect x="12" y="35" width="17" height="17" rx="4" fill="#a78bfa"/>
  <rect x="35" y="35" width="17" height="17" rx="4" fill="#475569"/>
</svg>
EOF

cat > "$BIN_DIR/wslg-dashboard" << EOF
#!/usr/bin/env bash
exec "$PYTHON_BIN" "$ROOT_DIR/app/main.py" "\$@"
EOF
chmod +x "$BIN_DIR/wslg-dashboard"

cat > "$APP_DIR/wslg-dashboard.desktop" << EOF
[Desktop Entry]
Type=Application
Name=WSLg Dashboard
Comment=Native Wayland windowed app dashboard for WSLg and Linux containers
Exec=$BIN_DIR/wslg-dashboard
Icon=wslg-dashboard
Terminal=false
Categories=System;Utility;
EOF

echo "Installed wslg-dashboard -> $BIN_DIR/wslg-dashboard"
echo "Desktop entry -> $APP_DIR/wslg-dashboard.desktop"
