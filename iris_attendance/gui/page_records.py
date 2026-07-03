"""
Attendance Records Browser
Home → Records → Subject Folders → Monthly Excel files → View attendance table
"""
import os
from datetime import datetime

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor

from gui.styles import (
    IRIS, MUTED, ACCENT, SUCCESS, DANGER, WARNING,
    CARD, CARD2, TEXT, SURFACE, MONO_FONT
)

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


class RecordsPage(QWidget):
    back = pyqtSignal()

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._current_folder = None
        self._current_file = None
        # navigation stack: 'folders' | 'files' | 'table'
        self._view = 'folders'
        self._build()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Header
        self.header = QFrame()
        self.header.setObjectName("topbar")
        self.header.setFixedHeight(46)
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(12, 0, 16, 0)
        self.back_btn = QPushButton("←")
        self.back_btn.setFixedSize(36, 36)
        self.back_btn.clicked.connect(self._go_back)
        hl.addWidget(self.back_btn)
        self.header_title = QLabel("Attendance Records")
        self.header_title.setObjectName("title")
        hl.addWidget(self.header_title)
        self.header_sub = QLabel("  ALL SUBJECTS")
        self.header_sub.setObjectName("subtitle")
        hl.addWidget(self.header_sub)
        hl.addStretch()
        root.addWidget(self.header)

        # Body
        body = QVBoxLayout()
        body.setContentsMargins(14, 12, 14, 12)
        body.setSpacing(10)

        # Breadcrumb
        self.breadcrumb = QLabel("Records")
        self.breadcrumb.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:10px; color:{MUTED};"
        )
        body.addWidget(self.breadcrumb)

        # Folder / file list
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(f"""
            QListWidget {{
                background: {CARD};
                border: 1px solid rgba(99,145,255,0.18);
                border-radius: 8px;
                outline: none;
            }}
            QListWidget::item {{
                padding: 12px 14px;
                border-bottom: 1px solid rgba(99,145,255,0.08);
                font-size: 13px;
            }}
            QListWidget::item:selected {{
                background: rgba(79,138,255,0.15);
                color: {TEXT};
            }}
            QListWidget::item:hover {{
                background: rgba(255,255,255,0.03);
            }}
        """)
        self.list_widget.itemClicked.connect(self._on_item_click)
        body.addWidget(self.list_widget)

        # Table view (hidden by default)
        self.table_frame = QFrame()
        self.table_frame.setObjectName("card")
        tf_lay = QVBoxLayout(self.table_frame)
        tf_lay.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget()
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background: {CARD};
                border: none;
                gridline-color: rgba(99,145,255,0.1);
                font-size: 11px;
                color: {TEXT};
            }}
            QHeaderView::section {{
                background: #1a2a4a;
                color: white;
                padding: 6px 8px;
                border: none;
                font-size: 11px;
                font-weight: bold;
            }}
            QTableWidget::item {{
                padding: 4px 8px;
            }}
            QTableWidget::item:selected {{
                background: rgba(79,138,255,0.2);
            }}
        """)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        tf_lay.addWidget(self.table)
        self.table_frame.hide()
        body.addWidget(self.table_frame)

        # Stats bar (shown when viewing table)
        self.stats_bar = QFrame()
        self.stats_bar.setObjectName("card")
        self.stats_bar.hide()
        sb_lay = QHBoxLayout(self.stats_bar)
        sb_lay.setContentsMargins(12, 8, 12, 8)
        self.stats_lbl = QLabel()
        self.stats_lbl.setStyleSheet(
            f"font-family:'DejaVu Sans Mono'; font-size:11px; color:{MUTED};"
        )
        sb_lay.addWidget(self.stats_lbl)
        body.addWidget(self.stats_bar)

        root.addLayout(body)

        # Load folders on start
        self._load_folders()

    # ── Navigation ─────────────────────────────────────────────────────────

    def showEvent(self, event):
        super().showEvent(event)
        self._view = 'folders'
        self._load_folders()

    def _go_back(self):
        if self._view == 'folders':
            self.back.emit()
        elif self._view == 'files':
            self._view = 'folders'
            self._load_folders()
        elif self._view == 'table':
            self._view = 'files'
            self._load_files(self._current_folder)

    def _on_item_click(self, item):
        if self._view == 'folders':
            folder_name = item.data(Qt.UserRole)
            if folder_name:
                self._current_folder = folder_name
                self._view = 'files'
                self._load_files(folder_name)
        elif self._view == 'files':
            file_path = item.data(Qt.UserRole)
            if file_path:
                self._current_file = file_path
                self._view = 'table'
                self._load_table(file_path)

    # ── Folder view ────────────────────────────────────────────────────────

    def _load_folders(self):
        self.list_widget.clear()
        self.list_widget.show()
        self.table_frame.hide()
        self.stats_bar.hide()
        self.header_title.setText("Attendance Records")
        self.header_sub.setText("  ALL SUBJECTS")
        self.breadcrumb.setText("Records")

        root = self.cfg.excel_root
        if not os.path.exists(root):
            item = QListWidgetItem("[DIR] No records yet — take attendance first")
            item.setForeground(QColor(MUTED))
            self.list_widget.addItem(item)
            return

        folders = sorted([
            f for f in os.listdir(root)
            if os.path.isdir(os.path.join(root, f))
        ])

        if not folders:
            item = QListWidgetItem("[DIR] No records yet — take attendance first")
            item.setForeground(QColor(MUTED))
            self.list_widget.addItem(item)
            return

        for folder in folders:
            folder_path = os.path.join(root, folder)
            # Count excel files inside
            files = [f for f in os.listdir(folder_path) if f.endswith('.xlsx')]
            # Parse teacher and subject from folder name
            parts = folder.rsplit('_', 1)
            teacher = parts[0].replace('_', ' ') if len(parts) == 2 else folder
            subject = parts[1] if len(parts) == 2 else ''

            item = QListWidgetItem()
            item.setText(f"[DIR]  {teacher}  —  {subject}     ({len(files)} file{'s' if len(files) != 1 else ''})")
            item.setData(Qt.UserRole, folder)
            item.setForeground(QColor(ACCENT))
            self.list_widget.addItem(item)

    # ── File view ──────────────────────────────────────────────────────────

    def _load_files(self, folder_name):
        self.list_widget.clear()
        self.list_widget.show()
        self.table_frame.hide()
        self.stats_bar.hide()

        parts = folder_name.rsplit('_', 1)
        teacher = parts[0].replace('_', ' ') if len(parts) == 2 else folder_name
        subject = parts[1] if len(parts) == 2 else ''

        self.header_title.setText(subject)
        self.header_sub.setText(f"  {teacher.upper()}")
        self.breadcrumb.setText(f"Records → {folder_name}")

        folder_path = os.path.join(self.cfg.excel_root, folder_name)
        files = sorted([
            f for f in os.listdir(folder_path) if f.endswith('.xlsx')
        ], reverse=True)

        if not files:
            item = QListWidgetItem("No Excel files found in this folder")
            item.setForeground(QColor(MUTED))
            self.list_widget.addItem(item)
            return

        for f in files:
            file_path = os.path.join(folder_path, f)
            size_kb = os.path.getsize(file_path) // 1024
            month = f.replace('.xlsx', '').replace('_', ' ')
            item = QListWidgetItem(f"[XLS]  {month}     ({size_kb} KB)")
            item.setData(Qt.UserRole, file_path)
            item.setForeground(QColor(SUCCESS))
            self.list_widget.addItem(item)

    # ── Table view ─────────────────────────────────────────────────────────

    def _load_table(self, file_path):
        if not HAS_OPENPYXL:
            return

        self.list_widget.hide()
        self.table_frame.show()
        self.stats_bar.show()

        month = os.path.basename(file_path).replace('.xlsx', '').replace('_', ' ')
        folder_name = os.path.basename(os.path.dirname(file_path))
        parts = folder_name.rsplit('_', 1)
        subject = parts[1] if len(parts) == 2 else folder_name

        self.header_title.setText(month)
        self.header_sub.setText(f"  {subject}")
        self.breadcrumb.setText(
            f"Records → {folder_name} → {month}"
        )

        try:
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            sheet_name = wb.sheetnames[0]
            ws = wb[sheet_name]

            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return

            # Find header row (row 3 in our format)
            header_row = None
            data_start = 0
            for i, row in enumerate(rows):
                if row and row[0] and str(row[0]).strip() in ('Roll No', 'Roll No.', 'Roll'):
                    header_row = i
                    data_start = i + 1
                    break

            if header_row is None:
                header_row = 2
                data_start = 3

            headers = [str(c) if c else '' for c in rows[header_row]]
            data_rows = rows[data_start:]

            # Set up table
            self.table.clear()
            self.table.setColumnCount(len(headers))
            self.table.setRowCount(len(data_rows))
            self.table.setHorizontalHeaderLabels(headers)

            present = 0
            absent = 0

            for r_idx, row in enumerate(data_rows):
                for c_idx, val in enumerate(row):
                    text = str(val) if val is not None else ''
                    cell = QTableWidgetItem(text)
                    cell.setTextAlignment(Qt.AlignCenter)

                    # Colour code P/A cells
                    if c_idx >= 2 and text:
                        if text.startswith('P'):
                            cell.setBackground(QColor(212, 237, 218))
                            cell.setForeground(QColor(10, 92, 54))
                            if r_idx == 0 or True:
                                present += 1
                        elif text == 'A':
                            cell.setBackground(QColor(248, 215, 218))
                            cell.setForeground(QColor(114, 28, 36))
                            absent += 1

                    self.table.setItem(r_idx, c_idx, cell)

            total = present + absent
            pct = round(present / total * 100) if total > 0 else 0
            self.stats_lbl.setText(
                f"Present: {present}   Absent: {absent}   "
                f"Total: {total}   Attendance: {pct}%"
            )

            wb.close()

        except Exception as e:
            self.stats_lbl.setText(f"Error reading file: {e}")
