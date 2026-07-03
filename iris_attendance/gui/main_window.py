"""
MainWindow – hosts QStackedWidget with all pages.
Wires signals between pages and shared objects.
"""
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QStackedWidget
)
from PyQt5.QtCore import Qt

from gui.styles import STYLESHEET, BG
from gui.widgets import TopBar, Toast
from gui.keyboard import VirtualKeyboard
from gui.page_home import HomePage
from gui.page_wifi import WifiPage
from gui.page_camera import CameraPage
from gui.page_register import TeacherRegPage, StudentRegPage
from gui.page_attendance import (
    SubjectPage,
    TeacherVerifyPage,
    LiveSessionPage,
    SummaryPage,
)
from gui.page_records import RecordsPage
from core.iris_engine import IrisEngine
from core.wifi_manager import WifiManager
from core.excel_writer import ExcelWriter


class MainWindow(QMainWindow):

    def __init__(self, db, cfg):
        super().__init__()
        self.db  = db
        self.cfg = cfg

        self.setWindowTitle("IRIS Attendance System")
        self.setStyleSheet(STYLESHEET)

        # ── Shared services ───────────────────────────────────────────────
        self.iris_engine = IrisEngine(
            camera_url=cfg.camera_url,
            threshold=cfg.iris_threshold,
        )
        self.wifi_mgr    = WifiManager()
        self.excel_writer = ExcelWriter(root_dir=cfg.excel_root)

        # ── Root layout ───────────────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        root_lay = QVBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Top bar (persistent)
        self.topbar = TopBar(cfg)
        root_lay.addWidget(self.topbar)

        # Page stack
        self.stack = QStackedWidget()
        root_lay.addWidget(self.stack)

        # ── Build pages ───────────────────────────────────────────────────
        self.home_page      = HomePage(cfg)
        self.wifi_page      = WifiPage(self.wifi_mgr, cfg)
        self.camera_page    = CameraPage(self.iris_engine, cfg)
        self.teacher_reg    = TeacherRegPage(self.iris_engine, db)
        self.student_reg    = StudentRegPage(self.iris_engine, db)
        self.subject_page   = SubjectPage(db)
        self.verify_page    = TeacherVerifyPage(self.iris_engine, db)
        self.live_page      = LiveSessionPage(self.iris_engine, db, self.excel_writer, cfg)
        self.summary_page   = SummaryPage(self.excel_writer)
        self.records_page   = RecordsPage(cfg)

        for p in [
            self.home_page, self.wifi_page, self.camera_page,
            self.teacher_reg, self.student_reg,
            self.subject_page, self.verify_page,
            self.live_page, self.summary_page,
            self.records_page,
        ]:
            self.stack.addWidget(p)

        # ── Wire signals ──────────────────────────────────────────────────

        # Home → pages
        self.home_page.go_attendance.connect(lambda: self._show(self.subject_page))
        self.home_page.go_wifi.connect(lambda: self._show(self.wifi_page))
        self.home_page.go_camera.connect(lambda: self._show(self.camera_page))
        self.home_page.go_reg_teacher.connect(lambda: self._show(self.teacher_reg))
        self.home_page.go_reg_student.connect(lambda: self._show(self.student_reg))
        self.home_page.go_records.connect(lambda: self._show(self.records_page))
        self.records_page.back.connect(self._go_home)

        # Back → home
        for page in [
            self.wifi_page, self.camera_page,
            self.teacher_reg, self.student_reg,
            self.subject_page,
        ]:
            page.back.connect(self._go_home)

        # Wifi connected
        self.wifi_page.connected.connect(self._on_wifi_connected)

        # Camera saved
        self.camera_page.saved.connect(self._on_camera_saved)

        # Attendance flow
        self.subject_page.proceed_new.connect(self._start_new_session)
        self.subject_page.proceed_resume.connect(self._start_resume_session)
        self.verify_page.back.connect(lambda: self._show(self.subject_page))
        self.verify_page.verified.connect(self._teacher_verified)
        self.live_page.session_ended.connect(self._session_ended)
        self.summary_page.go_home.connect(self._go_home)

        # Virtual keyboard
        self.keyboard = VirtualKeyboard(parent=self)
        self._install_keyboard(self)

        # Start on home
        self.stack.setCurrentWidget(self.home_page)

        # Global toast (shown on top of everything)
        self.toast = Toast(central)

    # ── Navigation helpers ────────────────────────────────────────────────

    def _show(self, page):
        self.stack.setCurrentWidget(page)

    def _go_home(self):
        self.home_page.refresh()
        self._show(self.home_page)

    # ── Event handlers ─────────────────────────────────────────────────────

    def _on_wifi_connected(self, ssid: str):
        self.topbar.update_wifi(ssid)
        self.home_page.refresh()

    def _on_camera_saved(self, ip: str):
        self.iris_engine.camera_url = self.cfg.camera_url
        self.home_page.refresh()

    def _start_new_session(self, subject_code: str):
        self.verify_page.set_context(subject_code, resume_session=None)
        self._show(self.verify_page)

    def _start_resume_session(self, subject_code: str, prev_session: dict):
        self.verify_page.set_context(subject_code, resume_session=prev_session)
        self._show(self.verify_page)

    def _teacher_verified(self, teacher: dict, session_id: int):
        self._show(self.live_page)
        self.live_page.start_session(teacher, session_id)

    def _session_ended(self, summary: dict):
        self.summary_page.load_summary(summary)
        self._show(self.summary_page)

    # ── Cleanup on close ──────────────────────────────────────────────────

    def _install_keyboard(self, widget):
        """Attach virtual keyboard to every QLineEdit in the window."""
        from PyQt5.QtWidgets import QLineEdit
        for inp in self.findChildren(QLineEdit):
            inp.setReadOnly(False)
            inp.mousePressEvent = lambda e, w=inp: self._show_kb(w)

    def _show_kb(self, widget):
        self.keyboard.show_for(widget, self.geometry())

    def closeEvent(self, event):
        self.iris_engine.release_camera()
        self.db.close()
        event.accept()
