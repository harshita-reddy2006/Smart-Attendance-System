#!/bin/bash
# Run IRIS Attendance System
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Use venv if available, otherwise system python
if [ -f "$SCRIPT_DIR/venv/bin/python3" ]; then
    PYTHON="$SCRIPT_DIR/venv/bin/python3"
else
    PYTHON="python3"
fi

# Ensure DISPLAY is set (needed when running from terminal on Pi desktop)
export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-/home/pi/.Xauthority}"

cd "$SCRIPT_DIR"
exec "$PYTHON" main.py "$@"
