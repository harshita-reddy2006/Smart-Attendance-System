from PyQt5.QtWidgets import (
    QWidget, QPushButton, QVBoxLayout, QHBoxLayout, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer


class VirtualKeyboard(QWidget):
    closed = pyqtSignal()

    ROWS = [
        ['1','2','3','4','5','6','7','8','9','0'],
        ['q','w','e','r','t','y','u','i','o','p'],
        ['a','s','d','f','g','h','j','k','l','⌫'],
        ['⇧','z','x','c','v','b','n','m','.','@'],
        ['SPACE','CLEAR','DONE']
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.target = None
        self.shift = False
        self._drag_pos = None
        self._press_pos = None
        self._long_press_timer = QTimer()
        self._long_press_timer.setSingleShot(True)
        self._long_press_timer.timeout.connect(self._start_drag)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setStyleSheet("""
            QWidget { background: #0e1420; border-radius: 10px; }
            QPushButton {
                background: #1c2235; color: #e2e8f4;
                border: 1px solid rgba(56,189,248,0.2);
                border-radius: 6px; font-size: 14px;
            }
            QPushButton:pressed { background: rgba(6,214,199,0.25); color: #06d6c7; }
            QPushButton#done {
                background: rgba(6,214,199,0.15);
                border-color: rgba(6,214,199,0.5);
                color: #06d6c7; font-weight: 700;
            }
            QPushButton#clear {
                background: rgba(248,113,113,0.1);
                border-color: rgba(248,113,113,0.35);
                color: #f87171;
            }
            QPushButton#shift {
                background: rgba(56,189,248,0.1);
                color: #38bdf8;
            }
        """)
        self._build()

    def _build(self):
        main = QVBoxLayout(self)
        main.setContentsMargins(8, 8, 8, 8)
        main.setSpacing(5)
        for row in self.ROWS:
            row_layout = QHBoxLayout()
            row_layout.setSpacing(4)
            for key in row:
                btn = QPushButton(key)
                if key == 'SPACE':
                    btn.setObjectName('space')
                    btn.setFixedHeight(38)
                    btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                elif key == 'DONE':
                    btn.setObjectName('done')
                    btn.setFixedHeight(38)
                    btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                elif key == 'CLEAR':
                    btn.setObjectName('clear')
                    btn.setFixedHeight(38)
                    btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                elif key == '⇧':
                    btn.setObjectName('shift')
                    btn.setFixedSize(52, 38)
                elif key == '⌫':
                    btn.setObjectName('back')
                    btn.setFixedSize(52, 38)
                else:
                    btn.setFixedSize(46, 38)
                btn.clicked.connect(lambda checked, k=key: self._on_key(k))
                row_layout.addWidget(btn)
            main.addLayout(row_layout)
        self.setFixedWidth(520)

    def _on_key(self, key):
        if key == 'DONE':
            self.hide()
            self.closed.emit()
            return
        if self.target is None:
            return
        if key == 'CLEAR':
            self.target.clear()
        elif key == 'SPACE':
            self.target.insert(' ')
        elif key == '⌫':
            self.target.backspace()
        elif key == '⇧':
            self.shift = not self.shift
            self._update_case()
        else:
            char = key.upper() if self.shift else key
            self.target.insert(char)
            if self.shift:
                self.shift = False
                self._update_case()

    def _update_case(self):
        for btn in self.findChildren(QPushButton):
            k = btn.text()
            if len(k) == 1 and k.isalpha():
                btn.setText(k.upper() if self.shift else k.lower())

    def show_for(self, widget, parent_geometry):
        self.target = widget
        self.move(
            parent_geometry.x() + (parent_geometry.width() - self.width()) // 2,
            parent_geometry.y() + parent_geometry.height() - self.height() - 10
        )
        self.show()
        self.raise_()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_pos = event.globalPos()
            self._drag_pos = None
            self._long_press_timer.start(600)

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._long_press_timer.stop()
        self._drag_pos = None

    def _start_drag(self):
        if self._press_pos:
            self._drag_pos = self._press_pos - self.frameGeometry().topLeft()
