# IRIS Attendance Management System

A complete touchscreen-based iris-scan attendance system for Raspberry Pi with a 800×480 display.

---

## Hardware Requirements

| Component | Specification |
|---|---|
| Raspberry Pi | 4B (2 GB+ RAM recommended) or 3B+ |
| Touchscreen | Official 7" DSI display (800×480) or any HDMI display |
| Phone (camera) | Android phone with **IP Webcam** app installed |
| Network | Both Pi and phone on the same WiFi network |
| Storage | 8 GB+ microSD card (Class 10) |

---

## Phone Camera Setup

1. Install **IP Webcam** (by Pavel Khlebovich) from Google Play Store — it is free.
2. Open the app → scroll to the bottom → tap **"Start server"**.
3. Note the IP address shown (e.g. `http://192.168.1.45:8080`).
4. In IRIS-AMS → **Change Camera IP** → enter the IP (just the numbers, e.g. `192.168.1.45`).
5. Press **Test Connection** to verify.

The app streams MJPEG video over HTTP. The system reads:
```
http://<ip>:8080/video
```

---

## Project Structure

```
iris_attendance/
├── main.py                  ← Entry point
├── requirements.txt
├── install.sh               ← One-time Pi setup
├── run.sh                   ← Launch script
│
├── core/
│   ├── iris_engine.py       ← OpenCV iris detection & IrisCode matching
│   ├── wifi_manager.py      ← nmcli-based WiFi control
│   └── excel_writer.py      ← openpyxl attendance spreadsheet writer
│
├── gui/
│   ├── main_window.py       ← QMainWindow + QStackedWidget router
│   ├── styles.py            ← Dark theme stylesheet + colour palette
│   ├── widgets.py           ← Shared widgets (TopBar, IrisScanPanel, Toast)
│   ├── page_home.py         ← Home menu (5 options)
│   ├── page_wifi.py         ← WiFi network selection
│   ├── page_camera.py       ← Camera IP configuration
│   ├── page_register.py     ← Teacher & Student registration + duplicate dialog
│   └── page_attendance.py   ← Subject entry → Teacher verify → Live session → Summary
│
└── utils/
    ├── config.py            ← JSON config persistence
    └── db.py                ← SQLite database (teachers, students, sessions, logs)

data/                        ← Auto-created on first run
├── iris_ams.db              ← SQLite database
├── config.json              ← Saved settings
└── attendance/
    └── <TeacherName>_<SubjectCode>/
        └── <Month>_<Year>.xlsx
```

---

## Installation (Raspberry Pi)

```bash
# 1. Clone or copy project to Pi
git clone <repo-url> /home/pi/iris_attendance
cd /home/pi/iris_attendance

# 2. Run setup (installs packages, creates service, desktop shortcut)
chmod +x install.sh
sudo ./install.sh

# 3. Reboot — system auto-starts on boot
sudo reboot
```

### Manual start (without service)
```bash
cd /home/pi/iris_attendance
chmod +x run.sh
./run.sh
```

### Development / non-Pi machine
```bash
pip install PyQt5 opencv-python numpy openpyxl
python3 main.py
```
On non-Pi machines `fullscreen` defaults to `False` (800×480 window).
WiFi scanning falls back to mock data when `nmcli` is unavailable.

---

## Configuration (`data/config.json`)

```json
{
  "camera_ip": "192.168.1.45",
  "camera_port": 8080,
  "wifi_ssid": "HomeNet_5G",
  "fullscreen": true,
  "session_duration_minutes": 40,
  "iris_match_threshold": 0.38
}
```

| Key | Description |
|---|---|
| `camera_ip` | IP address of phone running IP Webcam |
| `camera_port` | Port (default 8080 for IP Webcam) |
| `session_duration_minutes` | Auto-stop timer for attendance sessions |
| `iris_match_threshold` | Hamming distance threshold (0.32 = strict, 0.42 = lenient) |

---

## How to Use

### Register a Teacher
1. Home → **Register Teacher**
2. Enter full name and subject code (e.g. `CS401`)
3. Press **▶ SCAN IRIS** — hold phone camera near eye
4. Press **Register**

### Register a Student
1. Home → **Register Student**
2. Enter full name and roll number (e.g. `22CS001`)
3. Scan iris → Register

### Take Attendance
1. Home → **Take Attendance**
2. Enter subject code
3. If a previous session exists, choose **Update Previous** or **New Session**
4. Teacher scans iris to verify identity
5. System starts 40-minute countdown and continuously scans students
6. Each scan shows: `RECORDED ✓` / `DUPLICATE` / camera status
7. Press **■ STOP SESSION** to end early
8. Summary screen shows present/absent count and Excel file path

### Change WiFi
1. Home → **Change WiFi**
2. Select network from the list
3. Enter password if required → **Connect**

### Change Camera IP
1. Home → **Camera IP**
2. Enter new IP address
3. **Test Connection** — confirms stream is reachable
4. **Save & Apply**

---

## Excel File Format

Files are saved at:
```
data/attendance/<TeacherName>_<SubjectCode>/<Month>_<Year>.xlsx
```

Example: `data/attendance/Dr_Ravi_Kumar_CS401/March_2025.xlsx`

Each file contains one sheet per month. Layout:

| Roll No | Student Name | 14/03 09:00 | 21/03 09:00 | 28/03 09:00 |
|---|---|---|---|---|
| 22CS001 | Arun Reddy | P  09:04:22 | P  09:01:11 | A |
| 22CS002 | Priya Sharma | A | P  09:06:44 | P  09:00:59 |

- **P HH:MM:SS** = Present with exact timestamp
- **A** = Absent

To open the folder directly from the app: Summary page → **Open Folder**.

---

## Iris Recognition Pipeline

```
Phone Camera (MJPEG)
        ↓
  OpenCV VideoCapture
        ↓
  Haar Cascade eye detection
        ↓
  HoughCircles pupil localisation
        ↓
  Daugman rubber-sheet normalisation (64×512 strip)
        ↓
  8 Gabor filter responses → 2048-bit IrisCode
        ↓
  Hamming distance matching (threshold: 0.38)
```

### Tuning recognition accuracy

| Condition | Recommended action |
|---|---|
| Too many false positives | Lower `iris_match_threshold` (e.g. 0.32) |
| Students not being recognised | Raise threshold (e.g. 0.42) or re-register in better light |
| No eye detected | Ensure bright, even lighting; phone ~15–25 cm from eye |
| Pupil not found | Avoid strong backlighting; use front-facing selfie light |

---

## Duplicate Detection

When re-registering, the system checks **both**:
- Name match (case-insensitive)
- Iris scan match (Hamming distance)

A dialog appears:
- **Keep Existing** — discard new scan, keep old record
- **Replace** — overwrite with new name/scan
- **Cancel** — abort registration

---

## Troubleshooting

| Problem | Solution |
|---|---|
| Black screen on boot | Check `DISPLAY=:0` in service file; ensure desktop is loaded |
| Camera connection failed | Verify IP Webcam is running; both devices on same WiFi |
| WiFi list empty | Run `sudo nmcli device wifi rescan` in terminal |
| Excel file not created | Install openpyxl: `pip install openpyxl` |
| Iris never matches | Re-register student in better lighting; check threshold |
| Touch not working | Run `xinput list` to verify touchscreen is detected |

### Service logs
```bash
sudo journalctl -u iris-ams -f
```

---

## Dependencies

| Package | Purpose |
|---|---|
| PyQt5 | Touchscreen GUI framework |
| opencv-python | Camera capture, eye/iris detection |
| numpy | IrisCode computation |
| openpyxl | Excel file creation/editing |
| nmcli (system) | WiFi network management |
| sqlite3 (stdlib) | Database (no install needed) |

---

## License

MIT License — free for educational and institutional use.
