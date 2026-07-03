"""
Camera IP configuration page.
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QFrame
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread, QObject
from gui.styles import IRIS, MUTED, ACCENT, SUCCESS, DANGER, WARNING, CARD, TEXT
from gui.widgets import Toast


class _TestWorker(QObject):
    done = pyqtSignal(bool, str)
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
    def run(self):
        ok, msg = self.engine.test_camera()
        self.done.emit(ok, msg)


class CameraPage(QWidget):
    back  = pyqtSignal()
    saved = pyqtSignal(str)

    def __init__(self, iris_engine, cfg, parent=None):
        super().__init__(parent)
        self.iris_engine = iris_engine
        self.cfg         = cfg
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────
        header = QFrame()
        header.setObjectName("topbar")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 0, 16, 0)
        back_btn = QPushButton("←")
        back_btn.setFixedSize(36, 36)
        back_btn.clicked.connect(self.back)
        hl.addWidget(back_btn)
        lbl = QLabel("Camera IP Address")
        lbl.setObjectName("title")
        hl.addWidget(lbl)
        sub = QLabel("  PHONE CAMERA CONFIG")
        sub.setObjectName("subtitle")
        hl.addWidget(sub)
        hl.addStretch()
        root.addWidget(header)

        # ── Body ──────────────────────────────────────────────────────────
        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(12)

        # Current camera card
        cur_card = QFrame()
        cur_card.setObjectName("card")
        cl = QHBoxLayout(cur_card)
        cl.setContentsMargins(14, 12, 14, 12)
        cur_left = QVBoxLayout()
        self.current_ip_lbl = QLabel(self.cfg.get("camera_ip", "—"))
        self.current_ip_lbl.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:14px; color:{ACCENT};"
        )
        cur_left.addWidget(self.current_ip_lbl)
        port_lbl = QLabel(f"Port {self.cfg.get('camera_port', 8080)}  ·  MJPEG stream")
        port_lbl.setStyleSheet(f"font-size:10px; color:{MUTED};")
        cur_left.addWidget(port_lbl)
        cl.addLayout(cur_left)
        cl.addStretch()
        badge = QLabel("ACTIVE")
        badge.setStyleSheet(
            f"color:{SUCCESS}; background:rgba(34,201,123,0.1); "
            f"border:1px solid rgba(34,201,123,0.3); border-radius:4px; "
            f"font-family:'DejaVu Sans Mono'; font-size:10px; padding:2px 8px;"
        )
        cl.addWidget(badge)
        body.addWidget(cur_card)

        # New IP input
        ip_lbl = QLabel("NEW IP ADDRESS")
        ip_lbl.setObjectName("subtitle")
        body.addWidget(ip_lbl)

        self.ip_input = QLineEdit()
        self.ip_input.setPlaceholderText("e.g. 192.168.1.52")
        self.ip_input.setText(self.cfg.get("camera_ip", ""))
        body.addWidget(self.ip_input)

        # Test result
        self.result_lbl = QLabel("Enter an IP and press Test Connection")
        self.result_lbl.setStyleSheet(
            f"color:{MUTED}; font-family:'DejaVu Sans Mono'; font-size:11px; "
            f"background:{CARD}; border-radius:8px; padding:10px 12px;"
        )
        self.result_lbl.setWordWrap(True)
        body.addWidget(self.result_lbl)

        body.addStretch()

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.test_btn = QPushButton("Test Connection")
        self.test_btn.clicked.connect(self._test)
        btn_row.addWidget(self.test_btn)
        self.save_btn = QPushButton("Save & Apply")
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self._save)
        btn_row.addWidget(self.save_btn)
        body.addLayout(btn_row)

        root.addLayout(body)
        self.toast = Toast(self)

    # ── Test ──────────────────────────────────────────────────────────────

    def _test(self):
        ip = self.ip_input.text().strip()
        if not ip:
            self.toast.show_message("Enter an IP address first", Toast.ERROR)
            return

        self.test_btn.setEnabled(False)
        self.result_lbl.setText("Testing…")
        self.result_lbl.setStyleSheet(
            f"color:{IRIS}; font-family:'DejaVu Sans Mono'; font-size:11px; "
            f"background:{CARD}; border-radius:8px; padding:10px 12px;"
        )

        # Temporarily update engine URL for test
        port = self.cfg.get("camera_port", 8080)
        self.iris_engine.camera_url = f"http://{ip}:{port}/video"

        self._worker = _TestWorker(self.iris_engine)
        self._thread = QThread()
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.done.connect(self._on_test_done)
        self._worker.done.connect(self._thread.quit)
        self._thread.start()

    def _on_test_done(self, ok: bool, msg: str):
        self.test_btn.setEnabled(True)
        color = SUCCESS if ok else DANGER
        self.result_lbl.setText(("✓ " if ok else "✗ ") + msg)
        self.result_lbl.setStyleSheet(
            f"color:{color}; font-family:'DejaVu Sans Mono'; font-size:11px; "
            f"background:{CARD}; border-radius:8px; padding:10px 12px;"
        )

    # ── Save ──────────────────────────────────────────────────────────────

    def _save(self):
        ip = self.ip_input.text().strip()
        if not ip:
            self.toast.show_message("Enter an IP address first", Toast.ERROR)
            return
        self.cfg.set("camera_ip", ip)
        port = self.cfg.get("camera_port", 8080)
        self.iris_engine.camera_url = f"http://{ip}:{port}/video"
        self.current_ip_lbl.setText(ip)
        self.toast.show_message(f"Camera IP saved: {ip}", Toast.SUCCESS)
        self.saved.emit(ip)
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1400, self.back)
