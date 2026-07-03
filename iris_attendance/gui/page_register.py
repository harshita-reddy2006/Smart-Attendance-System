"""
Registration pages: Register Teacher & Register Student.
Handles duplicate detection (name + iris) with Keep / Replace / Cancel dialog.
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QFrame, QDialog,
    QDialogButtonBox, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal
from gui.styles import IRIS, MUTED, ACCENT, SUCCESS, DANGER, WARNING, CARD, TEXT, CARD2
from gui.widgets import IrisScanPanel, Toast


# ── Duplicate confirmation dialog ──────────────────────────────────────────────

class DuplicateDialog(QDialog):
    KEEP    = 0
    REPLACE = 1
    CANCEL  = 2

    def __init__(self, entity_type: str, existing_name: str, match_type: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Duplicate Detected")
        self.setModal(True)
        self.setFixedSize(360, 220)
        self.setStyleSheet(f"background:{CARD2}; color:{TEXT}; border-radius:12px;")
        self.choice = self.CANCEL

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        title = QLabel("⚠  Duplicate Detected")
        title.setStyleSheet(f"font-size:15px; font-weight:600; color:{WARNING};")
        lay.addWidget(title)

        desc = QLabel(
            f"A {entity_type} record matching by <b>{match_type}</b> already exists:<br><br>"
            f"<span style='font-family:monospace; color:{ACCENT};'>{existing_name}</span><br><br>"
            "Keep the existing record, or replace it with the new details?"
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"font-size:12px; color:{TEXT}; line-height:1.5;")
        lay.addWidget(desc)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        keep_btn = QPushButton("Keep Existing")
        keep_btn.setStyleSheet(
            f"background:rgba(79,138,255,0.1); border:1px solid rgba(79,138,255,0.4); color:{ACCENT}; border-radius:8px; padding:8px;"
        )
        keep_btn.clicked.connect(lambda: self._choose(self.KEEP))

        replace_btn = QPushButton("Replace")
        replace_btn.setStyleSheet(
            f"background:rgba(245,166,35,0.1); border:1px solid rgba(245,166,35,0.4); color:{WARNING}; border-radius:8px; padding:8px;"
        )
        replace_btn.clicked.connect(lambda: self._choose(self.REPLACE))

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet(
            f"background:{CARD}; border:1px solid rgba(99,145,255,0.2); color:{MUTED}; border-radius:8px; padding:8px;"
        )
        cancel_btn.clicked.connect(lambda: self._choose(self.CANCEL))

        btn_row.addWidget(keep_btn)
        btn_row.addWidget(replace_btn)
        btn_row.addWidget(cancel_btn)
        lay.addLayout(btn_row)

    def _choose(self, c):
        self.choice = c
        self.accept()


# ── Base registration page ─────────────────────────────────────────────────────

class _BaseRegPage(QWidget):
    back = pyqtSignal()

    def __init__(self, iris_engine, db, entity_type: str, parent=None):
        super().__init__(parent)
        self.iris_engine  = iris_engine
        self.db           = db
        self.entity_type  = entity_type   # "teacher" or "student"
        self._iris_code   = None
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
        back_btn.clicked.connect(self._on_back)
        hl.addWidget(back_btn)
        title_text = "Register Teacher" if self.entity_type == "teacher" else "Register Student"
        lbl = QLabel(title_text)
        lbl.setObjectName("title")
        hl.addWidget(lbl)
        sub = QLabel("  IRIS ENROLLMENT")
        sub.setObjectName("subtitle")
        hl.addWidget(sub)
        hl.addStretch()
        root.addWidget(header)

        # ── Body ──────────────────────────────────────────────────────────
        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 14)
        body.setSpacing(12)

        # Input fields row
        field_row = QHBoxLayout()
        field_row.setSpacing(12)

        # Field 1: Name
        col1 = QVBoxLayout()
        col1.setSpacing(4)
        n_lbl = QLabel("FULL NAME")
        n_lbl.setObjectName("subtitle")
        col1.addWidget(n_lbl)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(
            "Dr. Ravi Kumar" if self.entity_type == "teacher" else "Priya Sharma"
        )
        col1.addWidget(self.name_input)
        field_row.addLayout(col1)

        # Field 2: Subject code / Roll no
        col2 = QVBoxLayout()
        col2.setSpacing(4)
        if self.entity_type == "teacher":
            f2_lbl_text = "SUBJECT CODE"
            f2_placeholder = "CS401"
        else:
            f2_lbl_text = "ROLL NUMBER"
            f2_placeholder = "22CS001"
        f2_lbl = QLabel(f2_lbl_text)
        f2_lbl.setObjectName("subtitle")
        col2.addWidget(f2_lbl)
        self.field2_input = QLineEdit()
        self.field2_input.setPlaceholderText(f2_placeholder)
        col2.addWidget(self.field2_input)
        field_row.addLayout(col2)

        body.addLayout(field_row)

        # Iris scan panel
        self.iris_panel = IrisScanPanel(engine=self.iris_engine,
                                        label_text="IRIS SCAN")
        self.iris_panel.scan_complete.connect(self._on_scan_done)
        body.addWidget(self.iris_panel)

        body.addStretch()

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self._on_back)
        btn_row.addWidget(cancel_btn)
        self.save_btn = QPushButton("Register")
        self.save_btn.setObjectName("primary")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.save_btn)
        body.addLayout(btn_row)

        root.addLayout(body)
        self.toast = Toast(self)

    def showEvent(self, event):
        super().showEvent(event)
        self._reset()

    def _reset(self):
        self.name_input.clear()
        self.field2_input.clear()
        self._iris_code = None
        self.iris_panel.reset()
        self.save_btn.setEnabled(False)

    def _on_back(self):
        self.iris_panel.stop_scan()
        self.back.emit()

    def _on_scan_done(self, iris_code):
        self._iris_code = iris_code
        self.save_btn.setEnabled(True)

    # ── Save ──────────────────────────────────────────────────────────────

    def _on_save(self):
        name   = self.name_input.text().strip()
        field2 = self.field2_input.text().strip().upper()

        if not name:
            self.toast.show_message("Enter a name", Toast.ERROR)
            return
        if not field2:
            label = "subject code" if self.entity_type == "teacher" else "roll number"
            self.toast.show_message(f"Enter a {label}", Toast.ERROR)
            return
        if self._iris_code is None:
            self.toast.show_message("Iris scan required", Toast.ERROR)
            return

        if self.entity_type == "teacher":
            self._save_teacher(name, field2)
        else:
            self._save_student(name, field2)

    def _save_teacher(self, name: str, subject_code: str):
        # Check name duplicate
        existing_name = self.db.find_teacher_by_name(name)
        # Check iris duplicate (scan all templates)
        existing_iris = None
        iris_match_record = None
        all_teachers = self.db.get_all_teachers_with_iris()
        for t in all_teachers:
            if t.get("iris_template"):
                is_match, dist = self.iris_engine.match(self._iris_code, t["iris_template"])
                if is_match:
                    iris_match_record = t
                    break

        existing = existing_name or iris_match_record
        if existing:
            match_type = "name" if existing_name else "iris scan"
            existing_label = f"{existing['name']} ({existing['subject_code']})"
            dlg = DuplicateDialog("teacher", existing_label, match_type, self)
            dlg.exec_()
            if dlg.choice == DuplicateDialog.CANCEL:
                return
            elif dlg.choice == DuplicateDialog.KEEP:
                self.toast.show_message("Existing record kept", Toast.INFO)
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(1200, self.back)
                return
            else:  # REPLACE
                self.db.update_teacher(existing["id"], name, subject_code, self._iris_code)
                self.toast.show_message(f"✓ {name} updated", Toast.SUCCESS)
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(1400, self.back)
                return

        self.db.add_teacher(name, subject_code, self._iris_code)
        self.toast.show_message(f"✓ {name} registered", Toast.SUCCESS)
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1400, self.back)

    def _save_student(self, name: str, roll_no: str):
        existing_roll = self.db.get_student_by_roll(roll_no)
        existing_name = self.db.find_student_by_name(name)

        existing_iris = None
        all_students = self.db.get_all_students_with_iris()
        for s in all_students:
            if s.get("iris_template"):
                is_match, dist = self.iris_engine.match(self._iris_code, s["iris_template"])
                if is_match:
                    existing_iris = s
                    break

        existing = existing_roll or existing_name or existing_iris
        if existing:
            if existing_roll:
                match_type = "roll number"
            elif existing_name:
                match_type = "name"
            else:
                match_type = "iris scan"
            existing_label = f"{existing['name']} ({existing['roll_no']})"
            dlg = DuplicateDialog("student", existing_label, match_type, self)
            dlg.exec_()
            if dlg.choice == DuplicateDialog.CANCEL:
                return
            elif dlg.choice == DuplicateDialog.KEEP:
                self.toast.show_message("Existing record kept", Toast.INFO)
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(1200, self.back)
                return
            else:
                self.db.update_student(existing["id"], name, roll_no, self._iris_code)
                self.toast.show_message(f"✓ {name} updated", Toast.SUCCESS)
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(1400, self.back)
                return

        self.db.add_student(name, roll_no, self._iris_code)
        self.toast.show_message(f"✓ {name} registered", Toast.SUCCESS)
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1400, self.back)


# ── Concrete subclasses ────────────────────────────────────────────────────────

class TeacherRegPage(_BaseRegPage):
    def __init__(self, iris_engine, db, parent=None):
        super().__init__(iris_engine, db, "teacher", parent)


class StudentRegPage(_BaseRegPage):
    def __init__(self, iris_engine, db, parent=None):
        super().__init__(iris_engine, db, "student", parent)
