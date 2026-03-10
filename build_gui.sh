#!/usr/bin/env bash
# ============================================================
# Build GUI for Linux:
#   1) Standalone binary via PyInstaller
#   2) .deb package (optional, if dpkg-deb available)
#
# Prerequisites:
#   pip3 install pyinstaller
#   sudo apt install python3-tk   (if not installed)
#
# Output:
#   ./jmeter-compare-gui                            (standalone binary)
#   ./jmeter-compare-gui_2.0.0_amd64.deb            (.deb package)
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="jmeter-compare-gui"
APP_VERSION="2.0.0"
APP_DESC="JMeter Result Comparator — Compare 2-5 JMeter result folders with GUI"
ARCH="amd64"

echo "=== Building JMeter Compare GUI (Linux) ==="
echo

# -----------------------------------------------------------
# Step 1: Build standalone binary with PyInstaller
# -----------------------------------------------------------
echo "[1/4] Checking dependencies..."

if ! command -v pyinstaller &>/dev/null; then
    echo "  Installing PyInstaller..."
    pip3 install pyinstaller
fi

# Check python3-tk
python3 -c "import tkinter" 2>/dev/null || {
    echo "[ERROR] python3-tk not installed."
    echo "  Run: sudo apt install python3-tk"
    exit 1
}

echo "[2/4] Building standalone binary..."

rm -rf build/ dist/ *.spec

pyinstaller \
    --onefile \
    --windowed \
    --name "$APP_NAME" \
    --hidden-import=jmeter_compare \
    --add-data "jmeter_compare.py:." \
    --clean \
    --noconfirm \
    jmeter_compare_gui.py

cp -f "dist/$APP_NAME" "./$APP_NAME"
chmod +x "./$APP_NAME"

echo "  Binary: ./$APP_NAME ($(du -h "./$APP_NAME" | cut -f1))"

# Cleanup PyInstaller artifacts
rm -rf build/ dist/ *.spec

# -----------------------------------------------------------
# Step 2: Build .deb package
# -----------------------------------------------------------
echo "[3/4] Building .deb package..."

DEB_DIR="deb_build"
DEB_FILE="${APP_NAME}_${APP_VERSION}_${ARCH}.deb"

rm -rf "$DEB_DIR"

# Directory structure
mkdir -p "$DEB_DIR/DEBIAN"
mkdir -p "$DEB_DIR/usr/local/bin"
mkdir -p "$DEB_DIR/usr/share/applications"
mkdir -p "$DEB_DIR/usr/share/doc/$APP_NAME"

# Copy binary
cp "./$APP_NAME" "$DEB_DIR/usr/local/bin/$APP_NAME"
chmod 755 "$DEB_DIR/usr/local/bin/$APP_NAME"

# DEBIAN/control
cat > "$DEB_DIR/DEBIAN/control" << EOF
Package: $APP_NAME
Version: $APP_VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: Javis Team <javis@protontech.vn>
Description: $APP_DESC
 Compare 2-5 JMeter result folders side by side.
 Supports CSV, JTL (CSV and XML mode).
 Auto-detect JMeter files, skip non-JMeter files.
 Generate HTML reports and CSV summaries.
EOF

# DEBIAN/postinst
cat > "$DEB_DIR/DEBIAN/postinst" << 'EOF'
#!/bin/bash
echo "JMeter Compare GUI installed successfully."
echo "Run: jmeter-compare-gui"
EOF
chmod 755 "$DEB_DIR/DEBIAN/postinst"

# .desktop file (Linux app menu)
cat > "$DEB_DIR/usr/share/applications/$APP_NAME.desktop" << EOF
[Desktop Entry]
Name=JMeter Compare
Comment=$APP_DESC
Exec=/usr/local/bin/$APP_NAME
Terminal=false
Type=Application
Categories=Development;Testing;
Keywords=jmeter;performance;load;test;compare;
EOF

# Copyright
cat > "$DEB_DIR/usr/share/doc/$APP_NAME/copyright" << EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: $APP_NAME
Upstream-Contact: Javis Team <javis@protontech.vn>

Files: *
Copyright: 2026 Javis Team (Proton Technology)
License: MIT
EOF

# Build .deb
if command -v dpkg-deb &>/dev/null; then
    dpkg-deb --build --root-owner-group "$DEB_DIR" "$DEB_FILE"
    echo "  Package: ./$DEB_FILE ($(du -h "./$DEB_FILE" | cut -f1))"
else
    echo "  [SKIP] dpkg-deb not found. Install: sudo apt install dpkg"
    echo "  Binary is still available: ./$APP_NAME"
fi

# Cleanup
rm -rf "$DEB_DIR"

# -----------------------------------------------------------
# Done
# -----------------------------------------------------------
echo "[4/4] Done!"
echo
echo "=== Output ==="
echo "  Standalone binary : ./$APP_NAME"
if [ -f "$DEB_FILE" ]; then
    echo "  Debian package    : ./$DEB_FILE"
    echo
    echo "=== Install ==="
    echo "  sudo dpkg -i $DEB_FILE"
    echo "  # Then run: jmeter-compare-gui"
fi
echo
echo "=== Run directly ==="
echo "  ./$APP_NAME"
echo
