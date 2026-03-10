#!/usr/bin/env bash
# ============================================================
# Build standalone binary for Linux (PyInstaller)
#
# Prerequisites:
#   pip3 install pyinstaller
#
# Output:
#   dist/jmeter_compare  (single file, ~10MB)
# ============================================================

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Building JMeter Compare (Linux binary) ==="
echo

# Check/install PyInstaller
if ! command -v pyinstaller &>/dev/null; then
    echo "[INFO] Installing PyInstaller..."
    pip3 install pyinstaller
fi

echo "[1/2] Running PyInstaller..."
pyinstaller \
    --onefile \
    --name jmeter_compare \
    --console \
    --clean \
    --noconfirm \
    jmeter_compare.py

echo
echo "[2/2] Copying to current directory..."
cp -f dist/jmeter_compare .
chmod +x jmeter_compare

echo
echo "=== Build complete! ==="
echo "  Standalone: ./jmeter_compare"
echo "  Usage:      ./jmeter_compare /path/to/results/"
echo

# Cleanup
rm -rf build/ jmeter_compare.spec
