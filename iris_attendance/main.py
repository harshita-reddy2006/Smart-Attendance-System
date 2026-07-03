
#!/usr/bin/env python3
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
os.environ["QT_IM_MODULE"] = "none"

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from gui.main_window import MainWindow
from utils.db import Database
from utils.config import Config


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("IRIS Attendance System")
    app.setOrganizationName("IRIS-AMS")
    font = QFont("DejaVu Sans", 10)
    app.setFont(font)
    db = Database()
    db.initialize()
    cfg = Config()
    window = MainWindow(db, cfg)
    window.showFullScreen()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
