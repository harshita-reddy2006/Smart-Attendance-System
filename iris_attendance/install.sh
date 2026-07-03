#!/bin/bash
# ============================================================
#  IRIS Attendance System — Raspberry Pi Setup Script
#  Run once after cloning the project:
#    chmod +x install.sh && sudo ./install.sh
# ============================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$SCRIPT_DIR"

echo "================================================"
echo "  IRIS Attendance System — Setup"
echo "================================================"

# ── 1. System packages ────────────────────────────────────────────────────────
echo "[1/6] Installing system packages..."
apt-get update -qq
apt-get install -y \
    python3 python3-pip python3-venv \
    python3-pyqt5 \
    libopencv-dev python3-opencv \
    network-manager \
    libatlas-base-dev \
    fonts-dejavu \
    xdg-utils \
    --no-install-recommends

# ── 2. Python virtual environment ─────────────────────────────────────────────
echo "[2/6] Creating Python virtual environment..."
python3 -m venv "$PROJECT_DIR/venv" --system-site-packages
source "$PROJECT_DIR/venv/bin/activate"

# ── 3. Python dependencies ────────────────────────────────────────────────────
echo "[3/6] Installing Python dependencies..."
pip install --upgrade pip --quiet
pip install \
    opencv-python-headless \
    numpy \
    openpyxl \
    --quiet

# ── 4. Data directories ───────────────────────────────────────────────────────
echo "[4/6] Creating data directories..."
mkdir -p "$PROJECT_DIR/data/attendance"
mkdir -p "$PROJECT_DIR/data/records"
chmod -R 755 "$PROJECT_DIR/data"

# ── 5. Autostart on boot (systemd service) ────────────────────────────────────
echo "[5/6] Installing systemd service..."
cat > /etc/systemd/system/iris-ams.service << EOF
[Unit]
Description=IRIS Attendance Management System
After=graphical.target network.target
Wants=graphical.target

[Service]
Type=simple
User=pi
WorkingDirectory=$PROJECT_DIR
Environment=DISPLAY=:0
Environment=XAUTHORITY=/home/pi/.Xauthority
ExecStart=$PROJECT_DIR/venv/bin/python3 $PROJECT_DIR/main.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical.target
EOF

systemctl daemon-reload
systemctl enable iris-ams.service
echo "  Service installed: iris-ams.service"

# ── 6. Desktop shortcut ───────────────────────────────────────────────────────
echo "[6/6] Creating desktop shortcut..."
DESKTOP_DIR="/home/pi/Desktop"
mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_DIR/IRIS-AMS.desktop" << EOF
[Desktop Entry]
Name=IRIS Attendance System
Comment=Launch IRIS Attendance Management System
Exec=$PROJECT_DIR/venv/bin/python3 $PROJECT_DIR/main.py
Icon=camera
Terminal=false
Type=Application
Categories=Education;
EOF
chmod +x "$DESKTOP_DIR/IRIS-AMS.desktop"
chown pi:pi "$DESKTOP_DIR/IRIS-AMS.desktop"

echo ""
echo "================================================"
echo "  Setup complete!"
echo ""
echo "  To start manually:    ./run.sh"
echo "  To start as service:  sudo systemctl start iris-ams"
echo "  Logs:                 sudo journalctl -u iris-ams -f"
echo "================================================"
