"""
Reusable GUI widgets used across multiple pages.
"""
import threading
import time
from PyQt5.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton,
    QHBoxLayout, QVBoxLayout, QSizePolicy
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QThread, QObject
from PyQt5.QtGui import QColor, QPainter, QPen, QImage, QPixmap
import math

try:
    import cv2
    import numpy as np
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

from gui.styles import IRIS, MUTED, SUCCESS, DANGER, WARNING, TEXT, SURFACE, CARD, ACCENT


# ── Top bar ───────────────────────────────────────────────────────────────────

class TopBar(QFrame):
    """Header bar: brand | wifi status | clock."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setObjectName("topbar")
        self.setFixedHeight(46)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(12)

        # Brand
        brand = QLabel("IRIS · AMS")
        brand.setStyleSheet(f"color: {IRIS}; font-family: 'DejaVu Sans Mono'; "
                            f"font-size: 13px; font-weight: 700; letter-spacing: 3px;")
        lay.addWidget(brand)
        lay.addStretch()

        # Wifi chip
        self.wifi_label = QLabel()
        self.wifi_label.setStyleSheet(
            f"color: {SUCCESS}; font-family: 'DejaVu Sans Mono'; font-size: 10px; "
            f"padding: 2px 8px; border-radius: 10px; "
            f"border: 1px solid rgba(34,201,123,0.35); background: rgba(34,201,123,0.06);"
        )
        self.update_wifi(cfg.get("wifi_ssid", "") or "Not connected")
        lay.addWidget(self.wifi_label)

        # Clock
        self.clock_label = QLabel()
        self.clock_label.setStyleSheet(
            f"color: {MUTED}; font-family: 'DejaVu Sans Mono'; font-size: 11px;"
        )
        lay.addWidget(self.clock_label)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self):
        self.clock_label.setText(time.strftime("%H:%M:%S"))

    def update_wifi(self, ssid: str):
        self.wifi_label.setText(f"● {ssid or 'No WiFi'}")


# ── Iris scan animation widget ─────────────────────────────────────────────────

class IrisScanWidget(QWidget):
    """
    Animated iris ring + optional live camera feed overlay.
    States: idle | scanning | success | error
    """

    def __init__(self, size=120, parent=None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self._angle = 0.0
        self._state = "idle"   # idle | scanning | success | error
        self._scan_y = 0
        self._scan_dir = 1

        self._spin_timer = QTimer(self)
        self._spin_timer.timeout.connect(self._animate)

    def set_state(self, state: str):
        """state in {idle, scanning, success, error}"""
        self._state = state
        if state == "scanning":
            self._spin_timer.start(20)
        else:
            self._spin_timer.stop()
            self.update()

    def _animate(self):
        self._angle = (self._angle + 4) % 360
        self._scan_y = (self._scan_y + self._scan_dir * 2)
        if self._scan_y >= self._size - 20 or self._scan_y <= 20:
            self._scan_dir *= -1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        cx = self._size // 2
        cy = self._size // 2
        outer_r = cx - 4

        # Eye background
        p.setBrush(QColor(20, 30, 60))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2)

        # Iris rings (decorative)
        for i, alpha in [(int(outer_r * 0.9), 60), (int(outer_r * 0.65), 40)]:
            p.setPen(QPen(QColor(0, 212, 196, alpha), 1))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(cx - i, cy - i, i * 2, i * 2)

        # Pupil
        pr = int(outer_r * 0.28)
        p.setBrush(QColor(5, 8, 20))
        p.setPen(Qt.NoPen)
        p.drawEllipse(cx - pr, cy - pr, pr * 2, pr * 2)

        # Highlight
        p.setBrush(QColor(255, 255, 255, 60))
        p.drawEllipse(cx - pr // 2 - 4, cy - pr - 2, pr // 2, pr // 2)

        # Scan line (only when scanning)
        if self._state == "scanning":
            scan_color = QColor(0, 212, 196, 160)
            pen = QPen(scan_color, 1.5)
            p.setPen(pen)
            p.drawLine(cx - outer_r + 4, self._scan_y, cx + outer_r - 4, self._scan_y)

        # Outer spinning ring
        if self._state == "scanning":
            ring_pen = QPen(QColor(0, 212, 196, 220), 2.5)
            ring_pen.setCapStyle(Qt.RoundCap)
            p.setPen(ring_pen)
            p.setBrush(Qt.NoBrush)
            p.drawArc(2, 2, (cx - 2) * 2, (cy - 2) * 2,
                      int(self._angle * 16), int(260 * 16))
        elif self._state == "success":
            from PyQt5.QtCore import QPoint
            p.setPen(QPen(QColor(34, 201, 123), 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(2, 2, (cx - 2) * 2, (cy - 2) * 2)
            p.setPen(QPen(QColor(34, 201, 123), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPoint(cx - 14, cy + 4), QPoint(cx - 6, cy + 12))
            p.drawLine(QPoint(cx - 6, cy + 12), QPoint(cx + 14, cy - 10))
        elif self._state == "error":
            p.setPen(QPen(QColor(255, 91, 91), 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(2, 2, (cx - 2) * 2, (cy - 2) * 2)
        else:
            # idle — dim ring
            p.setPen(QPen(QColor(0, 212, 196, 60), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(2, 2, (cx - 2) * 2, (cy - 2) * 2)

        p.end()


# ── Camera preview widget ──────────────────────────────────────────────────────

class CameraPreview(QLabel):
    """Shows a live camera frame (scaled to fit)."""

    def __init__(self, width=200, height=150, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet(f"background:{CARD}; border-radius:8px; color:{MUTED}; font-size:11px;")
        self.setText("No camera")
        self._w = width
        self._h = height

    def update_frame(self, bgr_frame):
        if not HAS_CV2 or bgr_frame is None:
            return
        frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame.shape
        img = QImage(frame.data, w, h, ch * w, QImage.Format_RGB888)
        pix = QPixmap.fromImage(img).scaled(
            self._w, self._h, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.setPixmap(pix)


# ── Scan worker (QThread) ──────────────────────────────────────────────────────

class ScanWorker(QObject):
    """Runs iris capture in a background thread, emits signals."""
    finished   = pyqtSignal(object)   # IrisCode
    error      = pyqtSignal(str)
    frame_ready = pyqtSignal(object)  # numpy BGR frame

    def __init__(self, engine, stop_event, max_attempts=60):
        super().__init__()
        self.engine       = engine
        self.stop_event   = stop_event
        self.max_attempts = max_attempts

    def run(self):
        def on_success(code, frame):
            self.frame_ready.emit(frame)
            self.finished.emit(code)

        def on_error(msg):
            self.error.emit(msg)

        self.engine.scan_until_good(
            callback=on_success,
            error_callback=on_error,
            stop_event=self.stop_event,
            max_attempts=self.max_attempts,
        )


# ── Iris scan panel (composite) ────────────────────────────────────────────────

class IrisScanPanel(QWidget):
    """
    Full iris scanning UI block:
      [Animation ring]  [Status label]  [Scan button]
    Emits scan_complete(IrisCode) or scan_error(msg).
    """
    scan_complete = pyqtSignal(object)
    scan_error    = pyqtSignal(str)
    frame_ready   = pyqtSignal(object)

    def __init__(self, engine, label_text="IRIS SCAN", parent=None):
        super().__init__(parent)
        self.engine = engine
        self._thread = None
        self._worker = None
        self._stop_event = threading.Event()

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(10)

        lbl = QLabel(label_text)
        lbl.setStyleSheet(f"color:{MUTED}; font-family:'DejaVu Sans Mono'; font-size:10px; letter-spacing:2px;")
        lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(lbl)

        self.ring = IrisScanWidget(size=110)
        lay.addWidget(self.ring, alignment=Qt.AlignCenter)

        self.status_lbl = QLabel("Position eye in frame and press SCAN")
        self.status_lbl.setObjectName("iris-status")
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setWordWrap(True)
        lay.addWidget(self.status_lbl)

        self.scan_btn = QPushButton("▶  SCAN IRIS")
        self.scan_btn.setObjectName("scan-btn")
        self.scan_btn.setFixedWidth(130)
        self.scan_btn.clicked.connect(self.start_scan)
        lay.addWidget(self.scan_btn, alignment=Qt.AlignCenter)

    def set_status(self, msg: str, color: str = MUTED):
        self.status_lbl.setText(msg)
        self.status_lbl.setStyleSheet(f"color:{color}; font-size:12px; font-family:'DejaVu Sans Mono';")

    def start_scan(self):
        if not self.engine.open_camera():
            self.set_status("Camera not available — check IP", DANGER)
            self.ring.set_state("error")
            return

        self._stop_event.clear()
        self.ring.set_state("scanning")
        self.set_status("Scanning…", IRIS)
        self.scan_btn.setEnabled(False)

        self._worker = ScanWorker(self.engine, self._stop_event)
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_success)
        self._worker.error.connect(self._on_error)
        self._worker.frame_ready.connect(self.frame_ready)
        self._worker.finished.connect(self._thread.quit)
        self._thread.start()

    def _on_success(self, code):
        self.ring.set_state("success")
        self.set_status("✓ Iris captured", SUCCESS)
        self.scan_btn.setEnabled(False)
        self.scan_complete.emit(code)

    def _on_error(self, msg):
        self.set_status(msg, DANGER)

    def stop_scan(self):
        self._stop_event.set()
        if self._thread:
            self._thread.quit()
            self._thread.wait(500)

    def reset(self):
        self.stop_scan()
        self.ring.set_state("idle")
        self.set_status("Position eye in frame and press SCAN", MUTED)
        self.scan_btn.setEnabled(True)


# ── Toast notification ─────────────────────────────────────────────────────────

class Toast(QLabel):
    """Slide-up notification at the bottom of the screen."""

    SUCCESS = SUCCESS
    ERROR   = DANGER
    INFO    = IRIS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(36)
        self.setMinimumWidth(200)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, msg: str, color: str = INFO, duration=2500):
        self.setText(msg)
        self.setStyleSheet(
            f"color:{color}; background:{CARD}; border: 1px solid {color}; "
            f"border-radius:10px; padding:6px 18px; font-family:'DejaVu Sans Mono'; font-size:11px;"
        )
        self.adjustSize()
        if self.parent():
            pw = self.parent().width()
            self.move((pw - self.width()) // 2, self.parent().height() - 50)
        self.show()
        self.raise_()
        self._timer.start(duration)
