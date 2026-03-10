#!/usr/bin/env bash
# ============================================================
# JMeter Compare — Linux/macOS Launcher
# Usage:
#   ./run.sh /path/to/results/
#   ./run.sh file1.csv file2.csv
#   ./run.sh /path/to/results/ --recursive --apdex-t 1000
# ============================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="${SCRIPT_DIR}/jmeter_compare.py"

# Check if standalone binary exists
if [ -x "${SCRIPT_DIR}/jmeter_compare" ]; then
    "${SCRIPT_DIR}/jmeter_compare" "$@"
    exit $?
fi

# Find Python
if command -v python3 &>/dev/null; then
    PYTHON=python3
elif command -v python &>/dev/null; then
    PYTHON=python
else
    echo "[ERROR] Python not found. Install Python 3.8+"
    echo "        sudo apt install python3    # Debian/Ubuntu"
    echo "        sudo yum install python3    # CentOS/RHEL"
    exit 1
fi

# Check Python version >= 3.8
PY_VERSION=$($PYTHON -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)

if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 8 ]; }; then
    echo "[ERROR] Python 3.8+ required, found Python ${PY_VERSION}"
    exit 1
fi

exec $PYTHON "$PYTHON_SCRIPT" "$@"
