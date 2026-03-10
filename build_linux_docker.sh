#!/usr/bin/env bash
# ============================================================
# Build Linux binary + .deb using Docker
# Works on any platform with Docker installed (Windows, macOS, Linux)
#
# Prerequisites:
#   Docker running
#
# Output (in ./output/):
#   jmeter-compare-gui                   (standalone binary)
#   jmeter-compare-gui_2.0.0_amd64.deb  (.deb package)
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Building JMeter Compare GUI (Linux via Docker) ==="
echo

# Build Docker image
echo "[1/3] Building Docker image..."
docker build -f Dockerfile.build-linux -t jmeter-build-linux .

# Extract output
echo "[2/3] Extracting build artifacts..."
mkdir -p output
docker run --rm -v "$(pwd)/output:/host-output" jmeter-build-linux

# Done
echo "[3/3] Done!"
echo
echo "=== Output ==="
ls -lh output/
echo
echo "=== Install on Ubuntu ==="
echo "  sudo dpkg -i output/jmeter-compare-gui_2.0.0_amd64.deb"
echo "  jmeter-compare-gui"
echo
echo "=== Run directly ==="
echo "  chmod +x output/jmeter-compare-gui"
echo "  ./output/jmeter-compare-gui"
echo
