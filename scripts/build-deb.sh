#!/usr/bin/env bash
# Build a Debian/Ubuntu .deb package so users can install via:
#   sudo apt install ./dist/wslg-dashboard_<version>_all.deb
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="${1:-0.1.3}"
PKG="wslg-dashboard"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p \
  "$STAGE/DEBIAN" \
  "$STAGE/usr/lib/$PKG/app" \
  "$STAGE/usr/lib/$PKG/assets" \
  "$STAGE/usr/lib/$PKG/locales" \
  "$STAGE/usr/bin" \
  "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/pixmaps" \
  "$STAGE/usr/share/icons/hicolor/scalable/apps"

cp "$ROOT_DIR"/app/*.py "$STAGE/usr/lib/$PKG/app/"
cp "$ROOT_DIR"/locales/*.json "$STAGE/usr/lib/$PKG/locales/"
cp "$ROOT_DIR/assets/$PKG.svg" "$STAGE/usr/lib/$PKG/assets/$PKG.svg"
chmod 0644 "$STAGE/usr/lib/$PKG/app/"*.py "$STAGE/usr/lib/$PKG/locales/"*.json "$STAGE/usr/lib/$PKG/assets/$PKG.svg"
cp "$ROOT_DIR/assets/$PKG.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/$PKG.svg"
python3 - "$ROOT_DIR/assets/$PKG.svg" "$STAGE/usr/share/pixmaps/$PKG.png" << 'PYEOF'
import sys, gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(sys.argv[1], 256, 256, True)
pb.savev(sys.argv[2], "png", [], [])
PYEOF

cat > "$STAGE/usr/bin/$PKG" << 'EOF'
#!/usr/bin/env bash
exec /usr/bin/python3 /usr/lib/wslg-dashboard/app/main.py "$@"
EOF
chmod 0755 "$STAGE/usr/bin/$PKG"

cat > "$STAGE/usr/share/applications/$PKG.desktop" << 'EOF'
[Desktop Entry]
Type=Application
Name=WSLg Dashboard
Comment=Native Wayland windowed app dashboard for WSLg and Linux containers
Exec=/usr/bin/wslg-dashboard
Icon=/usr/share/pixmaps/wslg-dashboard.png
Terminal=false
Categories=System;Utility;
EOF

cat > "$STAGE/DEBIAN/control" << EOF
Package: $PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-gi, gir1.2-gtk-3.0, adwaita-icon-theme
Maintainer: WSLg Dashboard Contributors
Description: Native Wayland windowed app dashboard for WSLg
 Launch Linux GUI applications on your WSL host or inside running Docker
 containers as independent native Windows windows without a nested desktop.
EOF

mkdir -p "$ROOT_DIR/dist"
OUT="$ROOT_DIR/dist/${PKG}.deb"
dpkg-deb --build --root-owner-group "$STAGE" "$OUT"
echo "Built $OUT"
