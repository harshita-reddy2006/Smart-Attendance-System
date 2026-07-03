from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem,
    QLineEdit, QFrame, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread, QObject
from gui.styles import IRIS, MUTED, ACCENT, SUCCESS, DANGER, WARNING, CARD, CARD2, TEXT, SURFACE
from gui.widgets import Toast


class _ScanWorker(QObject):
    done = pyqtSignal(list)

    def __init__(self, mgr):
        super().__init__()
        self.mgr = mgr

    def run(self):
        nets = self.mgr.scan_networks()
        self.done.emit(nets)


class WifiPage(QWidget):
    back = pyqtSignal()
    connected = pyqtSignal(str)

    def __init__(self, wifi_mgr, cfg, parent=None):
        super().__init__(parent)
        self.wifi_mgr = wifi_mgr
        self.cfg = cfg
        self._selected_ssid = ""
        self._selected_secured = False
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("topbar")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 0, 16, 0)
        back_btn = QPushButton("←")
        back_btn.setFixedSize(36, 36)
        back_btn.clicked.connect(self.back)
        hl.addWidget(back_btn)
        title = QLabel("WiFi Networks")
        title.setObjectName("title")
        hl.addWidget(title)
        hl.addStretch()
        self.scan_btn = QPushButton("Refresh")
        self.scan_btn.setFixedHeight(30)
        self.scan_btn.clicked.connect(self.scan)
        hl.addWidget(self.scan_btn)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(10)

        hint = QLabel("Tap a network to connect. Make sure your phone is also on the same network.")
        hint.setWordWrap(True)
        hint.setStyleSheet(
            f"color:{WARNING}; font-size:11px;"
            f"background:rgba(251,191,36,0.06);"
            f"border:1px solid rgba(251,191,36,0.2);"
            f"border-radius:7px; padding:8px 10px;"
        )
        body.addWidget(hint)

        self.list_widget = QListWidget()
        self.list_widget.itemClicked.connect(self._on_select)
        body.addWidget(self.list_widget)

        self.pwd_frame = QFrame()
        self.pwd_frame.setObjectName("card")
        self.pwd_frame.hide()
        pl = QHBoxLayout(self.pwd_frame)
        pl.setContentsMargins(12, 8, 12, 8)
        pl.setSpacing(8)
        self.pwd_label = QLabel("Password:")
        self.pwd_label.setStyleSheet(f"font-size:11px; color:{MUTED};")
        pl.addWidget(self.pwd_label)
        self.pwd_input = QLineEdit()
        self.pwd_input.setPlaceholderText("Enter password…")
        self.pwd_input.setEchoMode(QLineEdit.Password)
        self.pwd_input.returnPressed.connect(self._do_connect)
        pl.addWidget(self.pwd_input)
        conn_btn = QPushButton("Connect")
        conn_btn.setObjectName("primary")
        conn_btn.setFixedWidth(90)
        conn_btn.clicked.connect(self._do_connect)
        pl.addWidget(conn_btn)
        body.addWidget(self.pwd_frame)

        body.addStretch()
        root.addLayout(body)
        self.toast = Toast(self)

    def showEvent(self, event):
        super().showEvent(event)
        self.scan()

    def scan(self):
        self.scan_btn.setEnabled(False)
        self.list_widget.clear()
        self.list_widget.addItem("Scanning for networks…")
        self._scan_worker = _ScanWorker(self.wifi_mgr)
        self._scan_thread = QThread()
        self._scan_worker.moveToThread(self._scan_thread)
        self._scan_thread.started.connect(self._scan_worker.run)
        self._scan_worker.done.connect(self._on_scan_done)
        self._scan_worker.done.connect(self._scan_thread.quit)
        self._scan_thread.start()

    def _on_scan_done(self, networks):
        self.scan_btn.setEnabled(True)
        self.list_widget.clear()
        current = self.cfg.get("wifi_ssid", "")
        if not networks:
            self.list_widget.addItem("No networks found — tap Refresh")
            return
        for net in networks:
            ssid = net["ssid"]
            signal = net["signal"]
            secured = net["secured"]
            bars = "████"[:max(1, signal // 25)] + "░" * (4 - max(1, signal // 25))
            lock = " [L]" if secured else ""
            in_use = net.get("in_use", False)
            saved = self.wifi_mgr.is_saved(ssid)
            saved_tag = " [saved]" if saved and not in_use else ""
            label = f"{'Connected: ' if in_use else ''}{ssid}{lock}{saved_tag}   {bars} {signal}%"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, net)
            if in_use or ssid == current:
                item.setForeground(Qt.green)
            elif saved:
                item.setForeground(Qt.cyan)
            self.list_widget.addItem(item)

    def _on_select(self, item):
        net = item.data(Qt.UserRole)
        if not net:
            return
        self._selected_ssid = net["ssid"]
        self._selected_secured = net["secured"]

        if net.get("in_use"):
            self.pwd_frame.hide()
            self.toast.show_message(f"Already connected to {net['ssid']}", Toast.INFO)
            return

        # If saved profile exists — connect directly, no password needed
        if net["secured"] and self.wifi_mgr.is_saved(net["ssid"]):
            self.pwd_frame.hide()
            self.toast.show_message("Saved profile found — connecting…", Toast.INFO)
            self._do_connect()
        elif net["secured"]:
            # New network — ask for password
            self.pwd_input.clear()
            self.pwd_label.setText(f"Password for {net['ssid']}:")
            self.pwd_frame.show()
            self.pwd_input.setFocus()
        else:
            self.pwd_frame.hide()
            self._do_connect()

    def _do_connect(self):
        ssid = self._selected_ssid
        pwd = self.pwd_input.text() if self._selected_secured and self.pwd_frame.isVisible() else ""
        if not ssid:
            return

        msg = QMessageBox()
        msg.setWindowTitle("Important")
        msg.setText(
            f"Before connecting to '{ssid}':\n\n"
            f"Make sure your phone (IP Webcam)\n"
            f"is ALSO connected to '{ssid}'\n"
            f"otherwise the camera will stop working.\n\n"
            f"Continue?"
        )
        msg.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
        if msg.exec_() == QMessageBox.Cancel:
            return

        self.pwd_frame.hide()
        self.toast.show_message(f"Connecting to {ssid}…", Toast.INFO, 5000)

        def on_success(connected_ssid):
            self.cfg.set("wifi_ssid", connected_ssid)
            self.toast.show_message(f"Connected to {connected_ssid}", Toast.SUCCESS)
            self.connected.emit(connected_ssid)
            from PyQt5.QtCore import QTimer
            QTimer.singleShot(1500, self.back)

        def on_error(err_msg):
            # If connection failed, maybe password changed — show password box
            if "Wrong password" in err_msg or "password" in err_msg.lower():
                self.pwd_input.clear()
                self.pwd_label.setText(f"Wrong password. Re-enter for {ssid}:")
                self.pwd_frame.show()
                self.toast.show_message("Wrong password — please re-enter", Toast.ERROR)
            else:
                self.toast.show_message(f"Failed: {err_msg}", Toast.ERROR)

        self.wifi_mgr.connect(ssid, pwd, on_success, on_error)
