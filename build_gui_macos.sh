#!/usr/bin/env bash
# ============================================================
# Build GUI for macOS:
#   1) Standalone .app bundle via PyInstaller
#   2) Optional .dmg (if create-dmg available)
#
# Prerequisites:
#   pip3 install pyinstaller
#   brew install python-tk@3.11   (if tkinter missing)
#   brew install create-dmg       (optional, for .dmg)
#
# Output:
#   ./JMeter Compare.app           (.app bundle)
#   ./JMeter-Compare-2.0.0.dmg     (.dmg, if create-dmg available)
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="JMeter Compare"
APP_VERSION="2.0.0"
BINARY_NAME="jmeter-compare-gui"

echo "=== Building JMeter Compare GUI (macOS) ==="
echo

# -----------------------------------------------------------
# Step 1: Check dependencies
# -----------------------------------------------------------
echo "[1/4] Checking dependencies..."

if ! command -v pyinstaller &>/dev/null; then
    echo "  Installing PyInstaller..."
    pip3 install pyinstaller
fi

# Check tkinter
python3 -c "import tkinter" 2>/dev/null || {
    echo "[ERROR] tkinter not installed."
    echo "  Run: brew install python-tk@3.11"
    echo "  Or:  brew install python-tk"
    exit 1
}

# -----------------------------------------------------------
# Step 2: Build .app bundle with PyInstaller
# -----------------------------------------------------------
echo "[2/4] Building .app bundle..."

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

# Copy .app bundle to current directory
if [ -d "dist/${APP_NAME}.app" ]; then
    rm -rf "./${APP_NAME}.app"
    cp -R "dist/${APP_NAME}.app" "./${APP_NAME}.app"
    echo "  App bundle: ./${APP_NAME}.app"
elif [ -f "dist/${APP_NAME}" ]; then
    # Fallback: standalone binary (--onefile mode)
    cp -f "dist/${APP_NAME}" "./${BINARY_NAME}"
    chmod +x "./${BINARY_NAME}"
    echo "  Binary: ./${BINARY_NAME} ($(du -h "./${BINARY_NAME}" | cut -f1))"
fi

# Cleanup PyInstaller artifacts
rm -rf build/ dist/ *.spec

# -----------------------------------------------------------
# Step 3: Build .dmg (optional)
# -----------------------------------------------------------
echo "[3/4] Building .dmg..."

DMG_FILE="${APP_NAME// /-}-${APP_VERSION}.dmg"

if [ -d "./${APP_NAME}.app" ] && command -v create-dmg &>/dev/null; then
    rm -f "$DMG_FILE"
    create-dmg \
        --volname "$APP_NAME" \
        --window-pos 200 120 \
        --window-size 600 400 \
        --icon-size 100 \
        --app-drop-link 425 178 \
        "$DMG_FILE" \
        "./${APP_NAME}.app"
    echo "  DMG: ./$DMG_FILE ($(du -h "./$DMG_FILE" | cut -f1))"
elif [ -d "./${APP_NAME}.app" ]; then
    echo "  [SKIP] create-dmg not found. Install: brew install create-dmg"
    echo "  .app bundle is still available: ./${APP_NAME}.app"
else
    echo "  [SKIP] No .app bundle found, skipping .dmg"
fi

# -----------------------------------------------------------
# Done
# -----------------------------------------------------------
echo "[4/4] Done!"
echo
echo "=== Output ==="
if [ -d "./${APP_NAME}.app" ]; then
    echo "  App bundle : ./${APP_NAME}.app"
    echo "  (Double-click to run, or drag to /Applications)"
fi
if [ -f "./${BINARY_NAME}" ]; then
    echo "  Binary     : ./${BINARY_NAME}"
fi
if [ -f "$DMG_FILE" ]; then
    echo "  DMG        : ./$DMG_FILE"
fi
echo
echo "=== Run ==="
if [ -d "./${APP_NAME}.app" ]; then
    echo "  open './${APP_NAME}.app'"
elif [ -f "./${BINARY_NAME}" ]; then
    echo "  ./${BINARY_NAME}"
fi
echo
