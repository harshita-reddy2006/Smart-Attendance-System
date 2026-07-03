"""
Home page – 5 menu buttons on the main screen.
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QPushButton, QLabel, QFrame
)
from PyQt5.QtCore import Qt, pyqtSignal
from gui.styles import IRIS, MUTED, ACCENT, SUCCESS, WARNING, CARD, CARD2, TEXT


class MenuButton(QFrame):
    clicked = pyqtSignal()

    def __init__(self, icon_text: str, title: str, subtitle: str,
                 icon_color: str, border_color: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet(
            f"QFrame#card {{ background:{CARD}; border:1px solid rgba(99,145,255,0.18); "
            f"border-radius:10px; }}"
            f"QFrame#card:hover {{ background:{CARD2}; border-color: {border_color}; }}"
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        # Icon badge
        icon_badge = QLabel(icon_text)
        icon_badge.setFixedSize(38, 38)
        icon_badge.setAlignment(Qt.AlignCenter)
        icon_badge.setStyleSheet(
            f"font-size:18px; background:rgba(0,0,0,0.3); "
            f"border-radius:8px; color:{icon_color};"
        )
        lay.addWidget(icon_badge)

        # Text
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(f"font-size:13px; font-weight:600; color:{TEXT};")
        sub_lbl   = QLabel(subtitle)
        sub_lbl.setStyleSheet(f"font-size:11px; color:{MUTED};")
        text_col.addWidget(title_lbl)
        text_col.addWidget(sub_lbl)
        lay.addLayout(text_col)
        lay.addStretch()

    def mousePressEvent(self, event):
        self.clicked.emit()

    def set_subtitle(self, text: str):
        # Update the second label
        lbl = self.findChildren(QLabel)[2]
        if lbl:
            lbl.setText(text)


class HomePage(QWidget):
    # Signals to request page navigation
    go_attendance   = pyqtSignal()
    go_wifi         = pyqtSignal()
    go_camera       = pyqtSignal()
    go_reg_teacher  = pyqtSignal()
    go_reg_student  = pyqtSignal()
    go_records      = pyqtSignal()

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 20)
        lay.setSpacing(10)

        prompt = QLabel("SELECT AN OPTION")
        prompt.setStyleSheet(
            f"color:{MUTED}; font-family:'DejaVu Sans Mono'; font-size:10px; letter-spacing:3px;"
        )
        prompt.setAlignment(Qt.AlignCenter)
        lay.addWidget(prompt)

        # ── Take Attendance (full-width) ──────────────────────────────────
        self.btn_att = MenuButton(
            icon_text="ATT", title="Take Attendance",
            subtitle="Start an iris-scan session",
            icon_color=IRIS, border_color=f"rgba(0,212,196,0.5)"
        )
        self.btn_att.setStyleSheet(
            f"QFrame#card {{ background:rgba(0,212,196,0.07); "
            f"border:1.5px solid rgba(0,212,196,0.3); border-radius:10px; }}"
            f"QFrame#card:hover {{ background:rgba(0,212,196,0.13); "
            f"border-color:rgba(0,212,196,0.6); }}"
        )
        self.btn_att.clicked.connect(self.go_attendance)
        lay.addWidget(self.btn_att)

        # ── 2-column grid ─────────────────────────────────────────────────
        grid = QGridLayout()
        grid.setSpacing(10)

        ssid = self.cfg.get("wifi_ssid", "") or "Not connected"
        self.btn_wifi = MenuButton(
            "WFI", "Change WiFi", ssid,
            icon_color=ACCENT, border_color=ACCENT
        )
        self.btn_wifi.clicked.connect(self.go_wifi)

        cam_ip = self.cfg.get("camera_ip", "")
        self.btn_cam = MenuButton(
            "CAM", "Camera IP", cam_ip,
            icon_color=WARNING, border_color=WARNING
        )
        self.btn_cam.clicked.connect(self.go_camera)

        self.btn_teacher = MenuButton(
            "TCH", "Register Teacher", "Enroll iris scan",
            icon_color="#9b8fff", border_color="#9b8fff"
        )
        self.btn_teacher.clicked.connect(self.go_reg_teacher)

        self.btn_student = MenuButton(
            "STU", "Register Student", "Enroll iris scan",
            icon_color=SUCCESS, border_color=SUCCESS
        )
        self.btn_student.clicked.connect(self.go_reg_student)

        self.btn_records = MenuButton(
            "[REC]", "Attendance Records", "View all Excel files",
            icon_color="#fbbf24", border_color="#fbbf24"
        )
        self.btn_records.clicked.connect(self.go_records)

        grid.addWidget(self.btn_wifi,   0, 0)
        grid.addWidget(self.btn_cam,    0, 1)
        grid.addWidget(self.btn_teacher,1, 0)
        grid.addWidget(self.btn_student,1, 1)
        grid.addWidget(self.btn_records,2, 0, 1, 2)

        lay.addLayout(grid)
        lay.addStretch()

    def refresh(self):
        """Call after wifi/camera changes to update subtitles."""
        ssid = self.cfg.get("wifi_ssid", "") or "Not connected"
        cam  = self.cfg.get("camera_ip", "")
        # Update subtitle labels
        labels = self.btn_wifi.findChildren(QLabel)
        if len(labels) >= 3:
            labels[2].setText(ssid)
        labels = self.btn_cam.findChildren(QLabel)
        if len(labels) >= 3:
            labels[2].setText(cam)
