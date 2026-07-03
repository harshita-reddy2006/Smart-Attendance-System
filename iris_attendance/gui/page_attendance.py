"""
Attendance flow pages:
  1. SubjectPage    – enter subject code + choose new/resume session
  2. TeacherVerifyPage – teacher iris scan to approve session
  3. LiveSessionPage   – 40-min countdown, auto-scan feed
  4. SummaryPage       – present/absent totals + Excel path
"""
import threading
import time
from datetime import datetime

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QListWidget, QListWidgetItem,
    QScrollArea, QSizePolicy, QDialog
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer, QThread, QObject

from gui.styles import (
    IRIS, MUTED, ACCENT, SUCCESS, DANGER, WARNING,
    CARD, CARD2, TEXT, SURFACE, MONO_FONT
)
from gui.widgets import IrisScanPanel, Toast


# ─────────────────────────────────────────────────────────────────────────────
# 1. Subject entry
# ─────────────────────────────────────────────────────────────────────────────

class SubjectPage(QWidget):
    back           = pyqtSignal()
    proceed_new    = pyqtSignal(str)     # subject_code
    proceed_resume = pyqtSignal(str, dict)  # subject_code, session_dict

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        header = QFrame()
        header.setObjectName("topbar")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 0, 16, 0)
        back_btn = QPushButton("←")
        back_btn.setFixedSize(36, 36)
        back_btn.clicked.connect(self.back)
        hl.addWidget(back_btn)
        lbl = QLabel("Take Attendance")
        lbl.setObjectName("title")
        hl.addWidget(lbl)
        step = QLabel("  STEP 1 — SUBJECT")
        step.setObjectName("subtitle")
        hl.addWidget(step)
        hl.addStretch()
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(12)

        hint = QLabel("Enter the subject code. The teacher will then verify identity via iris scan.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED}; font-size:12px;")
        body.addWidget(hint)

        from PyQt5.QtWidgets import QLineEdit
        code_lbl = QLabel("SUBJECT CODE")
        code_lbl.setObjectName("subtitle")
        body.addWidget(code_lbl)
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("e.g. CS401")
        self.code_input.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:16px; letter-spacing:2px;"
        )
        self.code_input.textChanged.connect(self._on_code_changed)
        body.addWidget(self.code_input)

        # Previous session card (hidden by default)
        self.prev_card = QFrame()
        self.prev_card.setStyleSheet(
            f"background:rgba(245,166,35,0.07); border:1px solid rgba(245,166,35,0.28); border-radius:10px;"
        )
        self.prev_card.hide()
        pl = QVBoxLayout(self.prev_card)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(6)
        prev_title = QLabel("Previous session found")
        prev_title.setStyleSheet(f"font-size:12px; font-weight:600; color:{WARNING};")
        pl.addWidget(prev_title)
        self.prev_info_lbl = QLabel()
        self.prev_info_lbl.setStyleSheet(f"font-size:11px; color:{MUTED}; font-family:'DejaVu Sans Mono';")
        pl.addWidget(self.prev_info_lbl)
        prev_btn_row = QHBoxLayout()
        prev_btn_row.setSpacing(8)
        update_btn = QPushButton("Update Previous Session")
        update_btn.setFixedHeight(32)
        update_btn.clicked.connect(self._on_resume)
        prev_btn_row.addWidget(update_btn)
        new_btn = QPushButton("New Session")
        new_btn.setObjectName("primary")
        new_btn.setFixedHeight(32)
        new_btn.clicked.connect(self._on_new)
        prev_btn_row.addWidget(new_btn)
        pl.addLayout(prev_btn_row)
        body.addWidget(self.prev_card)

        body.addStretch()

        btn_row = QHBoxLayout()
        cont_btn = QPushButton("Continue  →")
        cont_btn.setObjectName("primary")
        cont_btn.clicked.connect(self._on_new)
        btn_row.addWidget(cont_btn)
        body.addLayout(btn_row)

        root.addLayout(body)
        self.toast = Toast(self)
        self._last_session = None

    def showEvent(self, event):
        super().showEvent(event)
        self.code_input.clear()
        self.prev_card.hide()

    def _on_code_changed(self, text):
        code = text.strip().upper()
        if len(code) >= 3:
            sess = self.db.get_last_closed_session(code)
            if sess:
                self._last_session = sess
                info = (f"{sess['subject_code']}  ·  {sess['teacher_name']}  ·  "
                        f"{sess['date']}  ·  {sess.get('present_count', 0)} present")
                self.prev_info_lbl.setText(info)
                self.prev_card.show()
            else:
                self.prev_card.hide()
                self._last_session = None
        else:
            self.prev_card.hide()

    def _on_new(self):
        code = self.code_input.text().strip().upper()
        if not code:
            self.toast.show_message("Enter a subject code", Toast.ERROR)
            return
        self.proceed_new.emit(code)

    def _on_resume(self):
        code = self.code_input.text().strip().upper()
        if self._last_session:
            self.proceed_resume.emit(code, self._last_session)
        else:
            self._on_new()


# ─────────────────────────────────────────────────────────────────────────────
# 2. Teacher Verification
# ─────────────────────────────────────────────────────────────────────────────

class TeacherVerifyPage(QWidget):
    back     = pyqtSignal()
    verified = pyqtSignal(dict, int)    # teacher_dict, session_id

    def __init__(self, iris_engine, db, parent=None):
        super().__init__(parent)
        self.iris_engine = iris_engine
        self.db          = db
        self._subject_code  = ""
        self._resume_session = None  # dict if resuming
        self._build()

    def set_context(self, subject_code: str, resume_session=None):
        self._subject_code   = subject_code
        self._resume_session = resume_session
        self.subject_lbl.setText(subject_code)
        self.iris_panel.reset()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        header = QFrame()
        header.setObjectName("topbar")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 0, 16, 0)
        back_btn = QPushButton("←")
        back_btn.setFixedSize(36, 36)
        back_btn.clicked.connect(self.back)
        hl.addWidget(back_btn)
        lbl = QLabel("Teacher Verification")
        lbl.setObjectName("title")
        hl.addWidget(lbl)
        step = QLabel("  STEP 2 — IDENTITY")
        step.setObjectName("subtitle")
        hl.addWidget(step)
        hl.addStretch()
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(12)

        info_row = QHBoxLayout()
        info_row.addWidget(QLabel("Subject:"))
        self.subject_lbl = QLabel("—")
        self.subject_lbl.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; color:{ACCENT}; font-size:14px;"
        )
        info_row.addWidget(self.subject_lbl)
        info_row.addStretch()
        body.addLayout(info_row)

        hint = QLabel("The assigned teacher must scan their iris to start this session.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED}; font-size:12px;")
        body.addWidget(hint)

        self.iris_panel = IrisScanPanel(engine=self.iris_engine,
                                        label_text="TEACHER IRIS SCAN")
        self.iris_panel.scan_complete.connect(self._on_scan)
        body.addWidget(self.iris_panel)

        body.addStretch()
        root.addLayout(body)
        self.toast = Toast(self)

    def _on_scan(self, iris_code):
        # Match against all teachers
        teachers = self.db.get_all_teachers_with_iris()
        match, dist = self.iris_engine.identify(iris_code, teachers)
        if match is None:
            self.iris_panel.set_status("No matching teacher found — try again", DANGER)
            self.iris_panel.iris_panel if hasattr(self.iris_panel, 'iris_panel') else None
            self.iris_panel.ring.set_state("error")
            self.toast.show_message("Teacher not recognised", Toast.ERROR)
            QTimer.singleShot(2000, self.iris_panel.reset)
            return

        # Check subject assignment
        if match["subject_code"].upper() != self._subject_code.upper():
            self.iris_panel.set_status(
                f"✗  {match['name']} is not assigned to {self._subject_code}", DANGER
            )
            self.toast.show_message(f"Wrong teacher for {self._subject_code}", Toast.ERROR)
            QTimer.singleShot(2000, self.iris_panel.reset)
            return

        self.iris_panel.set_status(f"✓  Identity confirmed — {match['name']}", SUCCESS)

        # Create or reuse session
        if self._resume_session:
            session_id = self._resume_session["id"]
        else:
            session_id = self.db.create_session(self._subject_code, match["id"])

        QTimer.singleShot(800, lambda: self.verified.emit(match, session_id))


# ─────────────────────────────────────────────────────────────────────────────
# 3. Live Attendance Session
# ─────────────────────────────────────────────────────────────────────────────

class _ContinuousScanWorker(QObject):
    """Continuously scan frames and emit matches."""
    matched  = pyqtSignal(dict, float)   # student_dict, distance
    no_match = pyqtSignal(str)           # status message
    stopped  = pyqtSignal()

    def __init__(self, engine, students, stop_event):
        super().__init__()
        self.engine     = engine
        self.students   = students
        self.stop_event = stop_event

    def run(self):
        while not self.stop_event.is_set():
            frame = self.engine.read_frame()
            if frame is None:
                self.no_match.emit("Camera unavailable")
                self.stop_event.wait(1.0)
                continue

            code, msg = self.engine.extract_iris_code(frame)
            if code is None:
                self.no_match.emit(msg)
                self.stop_event.wait(0.1)
                continue

            match, dist = self.engine.identify(code, self.students)
            if match:
                self.matched.emit(match, dist)
                self.stop_event.wait(1.5)   # brief pause after a successful scan
            else:
                self.no_match.emit("No match — adjust position")
                self.stop_event.wait(0.1)

        self.stopped.emit()


class LiveSessionPage(QWidget):
    session_ended = pyqtSignal(dict)   # summary dict

    def __init__(self, iris_engine, db, excel_writer, cfg, parent=None):
        super().__init__(parent)
        self.iris_engine  = iris_engine
        self.db           = db
        self.excel_writer = excel_writer
        self.cfg          = cfg
        self._session_id  = None
        self._teacher     = None
        self._all_students = []
        self._present_rolls = set()
        self._stop_event  = threading.Event()
        self._scan_thread = None
        self._worker      = None
        self._seconds_left = 0
        self._build()

    def start_session(self, teacher: dict, session_id: int):
        self._teacher    = teacher
        self._session_id = session_id
        self._all_students = self.db.get_all_students_with_iris()

        # Reload already-present students if resuming
        existing = self.db.get_attendance_for_session(session_id)
        self._present_rolls = {r["roll_no"] for r in existing}

        # Update header
        self.subj_lbl.setText(f"{teacher['subject_code']}  —  {teacher['name']}")
        today = datetime.now().strftime("%d %b %Y")
        self.date_lbl.setText(today)
        total = len(self.db.get_all_students())
        self.cnt_absent.setText(str(total - len(self._present_rolls)))
        self.cnt_present.setText(str(len(self._present_rolls)))
        self.cnt_total.setText(str(total))
        self.feed_list.clear()

        # Timer
        self._seconds_left = self.cfg.session_minutes * 60
        self._update_timer()
        self._timer.start(1000)

        # Open camera and start scan
        if not self.iris_engine.open_camera():
            self._add_feed_item("[!] Camera unavailable", "", "CHECK CAMERA", DANGER)
            return

        self._stop_event.clear()
        self._worker = _ContinuousScanWorker(
            self.iris_engine, self._all_students, self._stop_event
        )
        self._scan_thread = QThread()
        self._worker.moveToThread(self._scan_thread)
        self._scan_thread.started.connect(self._worker.run)
        self._worker.matched.connect(self._on_match)
        self._worker.no_match.connect(self._on_no_match)
        self._worker.stopped.connect(self._scan_thread.quit)
        self._scan_thread.start()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header bar ────────────────────────────────────────────────────
        header = QFrame()
        header.setObjectName("topbar")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(12, 0, 12, 0)
        dot = QLabel("*")
        dot.setStyleSheet(f"color:{SUCCESS}; font-size:10px;")
        hl.addWidget(dot)
        live_lbl = QLabel("LIVE")
        live_lbl.setStyleSheet(f"color:{SUCCESS}; font-family:'DejaVu Sans Mono'; font-size:10px; letter-spacing:2px;")
        hl.addWidget(live_lbl)
        hl.addStretch()
        self.timer_lbl = QLabel("40:00")
        self.timer_lbl.setObjectName("timer")
        hl.addWidget(self.timer_lbl)
        root.addWidget(header)

        # ── Body ──────────────────────────────────────────────────────────
        body = QVBoxLayout()
        body.setContentsMargins(12, 10, 12, 10)
        body.setSpacing(8)

        # Subject info card
        info_card = QFrame()
        info_card.setObjectName("card")
        il = QHBoxLayout(info_card)
        il.setContentsMargins(12, 10, 12, 10)
        left_col = QVBoxLayout()
        self.subj_lbl = QLabel("—")
        self.subj_lbl.setStyleSheet(f"font-size:13px; font-weight:600;")
        left_col.addWidget(self.subj_lbl)
        self.date_lbl = QLabel("—")
        self.date_lbl.setStyleSheet(f"font-size:10px; color:{MUTED}; font-family:'DejaVu Sans Mono';")
        left_col.addWidget(self.date_lbl)
        il.addLayout(left_col)
        il.addStretch()
        timer_col = QVBoxLayout()
        timer_col.setAlignment(Qt.AlignRight)
        tl = QLabel("TIME LEFT")
        tl.setStyleSheet(f"font-size:9px; color:{MUTED}; font-family:'DejaVu Sans Mono';")
        timer_col.addWidget(tl)
        il.addLayout(timer_col)
        body.addWidget(info_card)

        # Stats row
        stats_row = QHBoxLayout()
        stats_row.setSpacing(8)
        present_card = QFrame()
        present_card.setObjectName("card")
        pl = QVBoxLayout(present_card)
        pl.setAlignment(Qt.AlignCenter)
        self.cnt_present = QLabel("0")
        self.cnt_present.setStyleSheet(f"font-family:'DejaVu Sans Mono'; font-size:22px; font-weight:700; color:{SUCCESS};")
        self.cnt_present.setAlignment(Qt.AlignCenter)
        pl.addWidget(self.cnt_present)
        pl.addWidget(self._make_lbl("Present"))
        absent_card = QFrame()
        absent_card.setObjectName("card")
        al = QVBoxLayout(absent_card)
        al.setAlignment(Qt.AlignCenter)
        self.cnt_absent = QLabel("0")
        self.cnt_absent.setStyleSheet(f"font-family:'DejaVu Sans Mono'; font-size:22px; font-weight:700; color:{DANGER};")
        self.cnt_absent.setAlignment(Qt.AlignCenter)
        al.addWidget(self.cnt_absent)
        al.addWidget(self._make_lbl("Absent"))
        total_card = QFrame()
        total_card.setObjectName("card")
        tl = QVBoxLayout(total_card)
        tl.setAlignment(Qt.AlignCenter)
        self.cnt_total = QLabel("0")
        self.cnt_total.setStyleSheet(f"font-family:'DejaVu Sans Mono'; font-size:22px; font-weight:700; color:{ACCENT};")
        self.cnt_total.setAlignment(Qt.AlignCenter)
        tl.addWidget(self.cnt_total)
        tl.addWidget(self._make_lbl("Total"))
        stats_row.addWidget(present_card)
        stats_row.addWidget(absent_card)
        stats_row.addWidget(total_card)
        body.addLayout(stats_row)

        # Feed
        feed_frame = QFrame()
        feed_frame.setObjectName("card")
        feed_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        fl = QVBoxLayout(feed_frame)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(0)
        feed_hdr = QFrame()
        feed_hdr.setStyleSheet(f"background:transparent; border-bottom:1px solid rgba(99,145,255,0.12);")
        fhl = QHBoxLayout(feed_hdr)
        fhl.setContentsMargins(12, 6, 12, 6)
        self.feed_dot = QLabel("*")
        self.feed_dot.setStyleSheet(f"color:{SUCCESS}; font-size:8px;")
        fhl.addWidget(self.feed_dot)
        fhl.addWidget(QLabel("Scan feed"))
        fhl.addStretch()
        fl.addWidget(feed_hdr)
        self.feed_list = QListWidget()
        self.feed_list.setStyleSheet(
            f"QListWidget {{ background:transparent; border:none; }}"
            f"QListWidget::item {{ padding:5px 10px; border-bottom:1px solid rgba(255,255,255,0.03); }}"
        )
        fl.addWidget(self.feed_list)
        body.addWidget(feed_frame)

        # Controls
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(8)
        self.stop_btn = QPushButton("■  STOP SESSION")
        self.stop_btn.setObjectName("danger")
        self.stop_btn.setFixedHeight(38)
        self.stop_btn.clicked.connect(self.stop_session)
        ctrl_row.addWidget(self.stop_btn)
        hint = QLabel("Pointing phone camera at student's eye")
        hint.setStyleSheet(
            f"color:{MUTED}; font-size:10px; font-family:'DejaVu Sans Mono'; "
            f"background:{CARD}; border-radius:8px; padding:4px 10px;"
        )
        ctrl_row.addWidget(hint, stretch=1)
        body.addLayout(ctrl_row)

        root.addLayout(body)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        self.toast = Toast(self)

    def _make_lbl(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"font-size:10px; color:{MUTED};")
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def _stat_card(self, value: str, label: str, color: str) -> QLabel:
        card = QFrame()
        card.setObjectName("card")
        vl = QVBoxLayout(card)
        vl.setContentsMargins(8, 8, 8, 8)
        vl.setAlignment(Qt.AlignCenter)
        num = QLabel(value)
        num.setObjectName("stat-num")
        num.setStyleSheet(f"font-family:'DejaVu Sans Mono'; font-size:22px; font-weight:700; color:{color};")
        num.setAlignment(Qt.AlignCenter)
        lbl = QLabel(label)
        lbl.setStyleSheet(f"font-size:10px; color:{MUTED};")
        lbl.setAlignment(Qt.AlignCenter)
        vl.addWidget(num)
        vl.addWidget(lbl)
        return num   # return the num label for easy updating

    # ── Timer ──────────────────────────────────────────────────────────────

    def _tick(self):
        self._seconds_left -= 1
        self._update_timer()
        if self._seconds_left <= 0:
            self.stop_session()

    def _update_timer(self):
        m = self._seconds_left // 60
        s = self._seconds_left % 60
        self.timer_lbl.setText(f"{m:02d}:{s:02d}")
        if self._seconds_left <= 300:   # last 5 minutes — turn red
            self.timer_lbl.setStyleSheet(
                f"font-family:'DejaVu Sans Mono'; font-size:24px; font-weight:700; color:{DANGER};"
            )

    # ── Scan callbacks ─────────────────────────────────────────────────────

    def _on_match(self, student: dict, dist: float):
        roll = student["roll_no"]
        name = student["name"]
        already = roll in self._present_rolls
        marked  = self.db.mark_present(self._session_id, student["id"])

        if already or not marked:
            self._add_feed_item(name, roll, "DUPLICATE", WARNING)
            return

        self._present_rolls.add(roll)
        total = len(self.db.get_all_students())
        present = len(self._present_rolls)
        self.cnt_present.setText(str(present))
        self.cnt_absent.setText(str(total - present))
        self._add_feed_item(name, roll, "RECORDED ✓", SUCCESS)

    def _on_no_match(self, msg: str):
        pass   # silently ignore — too noisy for the feed

    def _add_feed_item(self, name: str, roll: str, status: str, color: str):
        ts = datetime.now().strftime("%H:%M")
        item = QListWidgetItem()
        text = f"{name}  |  {roll}  |  {ts}  |  {status}"
        item.setText(text)
        item.setForeground(__import__('PyQt5.QtGui', fromlist=['QColor']).QColor(color))
        item.setSizeHint(__import__('PyQt5.QtCore', fromlist=['QSize']).QSize(0, 28))
        self.feed_list.insertItem(0, item)

    # ── Stop ───────────────────────────────────────────────────────────────

    def stop_session(self):
        self._timer.stop()
        self._stop_event.set()
        if self._scan_thread:
            self._scan_thread.quit()
            self._scan_thread.wait(1000)

        self.iris_engine.release_camera()
        self.db.close_session(self._session_id)

        # Write Excel
        all_students = self.db.get_all_students()
        attendance   = self.db.get_attendance_for_session(self._session_id)
        today  = datetime.now().strftime("%Y-%m-%d")
        now_t  = datetime.now().strftime("%H:%M:%S")
        try:
            path = self.excel_writer.save_session(
                teacher_name   = self._teacher["name"],
                subject_code   = self._teacher["subject_code"],
                session_date   = today,
                session_start  = now_t,
                all_students   = all_students,
                present_records= attendance,
            )
        except Exception as e:
            path = f"(Excel error: {e})"

        total   = len(all_students)
        present = len(attendance)
        summary = {
            "teacher":     self._teacher,
            "session_id":  self._session_id,
            "present":     present,
            "absent":      total - present,
            "total":       total,
            "excel_path":  path,
        }
        self.session_ended.emit(summary)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Summary Page
# ─────────────────────────────────────────────────────────────────────────────

class SummaryPage(QWidget):
    go_home = pyqtSignal()

    def __init__(self, excel_writer, parent=None):
        super().__init__(parent)
        self.excel_writer = excel_writer
        self._teacher = None
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        header = QFrame()
        header.setObjectName("topbar")
        header.setFixedHeight(46)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 0, 16, 0)
        lbl = QLabel("Session Complete")
        lbl.setObjectName("title")
        hl.addWidget(lbl)
        sub = QLabel("  ATTENDANCE RECORDED")
        sub.setObjectName("subtitle")
        hl.addWidget(sub)
        hl.addStretch()
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(12)

        # Hero %
        hero = QFrame()
        hero.setObjectName("card")
        hl2 = QVBoxLayout(hero)
        hl2.setContentsMargins(20, 16, 20, 16)
        hl2.setAlignment(Qt.AlignCenter)
        self.pct_lbl = QLabel("0%")
        self.pct_lbl.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:44px; font-weight:700; color:{IRIS};"
        )
        self.pct_lbl.setAlignment(Qt.AlignCenter)
        hl2.addWidget(self.pct_lbl)
        rate_lbl = QLabel("Attendance rate")
        rate_lbl.setStyleSheet(f"color:{MUTED}; font-size:11px;")
        rate_lbl.setAlignment(Qt.AlignCenter)
        hl2.addWidget(rate_lbl)
        body.addWidget(hero)

        # Stats row
        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)

        present_card = QFrame()
        present_card.setObjectName("card")
        pl = QVBoxLayout(present_card)
        pl.setAlignment(Qt.AlignCenter)
        self.sum_present = QLabel("0")
        self.sum_present.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:28px; font-weight:700; color:{SUCCESS};"
        )
        self.sum_present.setAlignment(Qt.AlignCenter)
        pl.addWidget(self.sum_present)
        pl.addWidget(self._muted_lbl("Students Present"))
        stats_row.addWidget(present_card)

        absent_card = QFrame()
        absent_card.setObjectName("card")
        al = QVBoxLayout(absent_card)
        al.setAlignment(Qt.AlignCenter)
        self.sum_absent = QLabel("0")
        self.sum_absent.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:28px; font-weight:700; color:{DANGER};"
        )
        self.sum_absent.setAlignment(Qt.AlignCenter)
        al.addWidget(self.sum_absent)
        al.addWidget(self._muted_lbl("Students Absent"))
        stats_row.addWidget(absent_card)
        body.addLayout(stats_row)

        # Excel path
        excel_card = QFrame()
        excel_card.setStyleSheet(
            f"background:rgba(34,201,123,0.06); border:1px solid rgba(34,201,123,0.22); border-radius:10px;"
        )
        el = QHBoxLayout(excel_card)
        el.setContentsMargins(14, 12, 14, 12)
        el.setSpacing(10)
        folder_icon = QLabel("[DIR]")
        folder_icon.setStyleSheet("font-size:22px;")
        el.addWidget(folder_icon)
        path_col = QVBoxLayout()
        saved_lbl = QLabel("Saved to Excel")
        saved_lbl.setStyleSheet(f"font-weight:600; color:{SUCCESS}; font-size:12px; font-family:'DejaVu Sans Mono';")
        path_col.addWidget(saved_lbl)
        self.excel_path_lbl = QLabel("—")
        self.excel_path_lbl.setStyleSheet(f"font-size:10px; color:{MUTED}; font-family:'DejaVu Sans Mono';")
        self.excel_path_lbl.setWordWrap(True)
        path_col.addWidget(self.excel_path_lbl)
        el.addLayout(path_col)
        self.open_folder_btn = QPushButton("📁 Open Folder")
        self.open_folder_btn.setFixedHeight(36)
        self.open_folder_btn.setMinimumWidth(120)
        self.open_folder_btn.clicked.connect(self._open_folder)
        el.addWidget(self.open_folder_btn)
        body.addWidget(excel_card)

        body.addStretch()

        home_btn = QPushButton("←  Back to Home")
        home_btn.setObjectName("primary")
        home_btn.clicked.connect(self.go_home)
        body.addWidget(home_btn)

        root.addLayout(body)

    def _muted_lbl(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color:{MUTED}; font-size:11px;")
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def load_summary(self, summary: dict):
        self._teacher = summary.get("teacher")
        total   = summary["total"]
        present = summary["present"]
        pct     = round(present / total * 100) if total > 0 else 0
        self.pct_lbl.setText(f"{pct}%")
        self.sum_present.setText(str(present))
        self.sum_absent.setText(str(summary["absent"]))
        path = summary.get("excel_path", "—")
        self.excel_path_lbl.setText(path)

    def _open_folder(self):
        if self._teacher and self.excel_writer:
            self.excel_writer.open_folder(
                self._teacher["name"],
                self._teacher["subject_code"]
            )
