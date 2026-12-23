import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from app.core.application import JobEmailApplication


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#101113"))
    palette.setColor(QPalette.WindowText, QColor("#E8E8EA"))
    palette.setColor(QPalette.Base, QColor("#121316"))
    palette.setColor(QPalette.AlternateBase, QColor("#191A1E"))
    palette.setColor(QPalette.ToolTipBase, QColor("#202126"))
    palette.setColor(QPalette.ToolTipText, QColor("#E8E8EA"))
    palette.setColor(QPalette.Text, QColor("#E8E8EA"))
    palette.setColor(QPalette.Button, QColor("#1B1C20"))
    palette.setColor(QPalette.ButtonText, QColor("#E8E8EA"))
    palette.setColor(QPalette.BrightText, QColor("#EF6464"))
    palette.setColor(QPalette.Link, QColor("#D8B42E"))
    palette.setColor(QPalette.Highlight, QColor("#78631F"))
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet("""
        QWidget {
            color: #E8E8EA;
            background-color: #101113;
        }
        QMainWindow, QDialog {
            background-color: #101113;
        }
        QWidget#sidebar {
            background-color: #141518;
            border-right: 1px solid #292A2F;
        }
        QFrame#settingsCard {
            background-color: #191A1E;
            border: 1px solid #2B2C31;
            border-radius: 8px;
        }
        QFrame#contentCard {
            background-color: #191A1E;
            border: 1px solid #2B2C31;
            border-radius: 8px;
        }
        QScrollArea {
            background: transparent;
            border: none;
        }
        QLabel {
            background: transparent;
        }
        QPushButton {
            background-color: #1B1C20;
            color: #E8E8EA;
            border: 1px solid #303137;
            border-radius: 6px;
            padding: 8px 12px;
            min-height: 18px;
        }
        QPushButton:hover {
            border-color: #9B8127;
            color: #E4C44A;
        }
        QPushButton:pressed {
            background-color: #29271F;
        }
        QPushButton:checked {
            background-color: #24231E;
            border: 1px solid #B79A2E;
            color: #E2C03B;
        }
        QPushButton[primary="true"] {
            background-color: #D8B42E;
            color: #111214;
            border: 1px solid #D8B42E;
            font-weight: 600;
        }
        QPushButton[primary="true"]:hover {
            background-color: #E5C542;
            border-color: #E5C542;
            color: #111214;
        }
        QPushButton[primary="true"]:pressed {
            background-color: #B89724;
        }
        QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {
            background-color: #121316;
            color: #E8E8EA;
            border: 1px solid #303137;
            border-radius: 6px;
            padding: 8px;
            selection-background-color: #78631F;
        }
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
        QSpinBox:focus, QComboBox:focus {
            border-color: #B79A2E;
        }
        QComboBox QAbstractItemView {
            background-color: #191A1E;
            color: #E8E8EA;
            selection-background-color: #29271F;
            border: 1px solid #303137;
        }
        QTableWidget, QTableView {
            background-color: #151619;
            alternate-background-color: #191A1E;
            color: #E8E8EA;
            border: 1px solid #292A2F;
            border-radius: 6px;
            gridline-color: #292A2F;
            selection-background-color: #302B1B;
            selection-color: #F1D35B;
        }
        QHeaderView::section {
            background-color: #1B1C20;
            color: #C7C7CA;
            border: none;
            border-bottom: 1px solid #34353A;
            padding: 8px;
            font-weight: 600;
        }
        QTableCornerButton::section {
            background-color: #1B1C20;
            border: none;
        }
        QProgressBar {
            background-color: #191A1E;
            border: 1px solid #303137;
            border-radius: 5px;
            text-align: center;
        }
        QProgressBar::chunk {
            background-color: #D8B42E;
            border-radius: 4px;
        }
        QScrollBar:vertical {
            background: #101113;
            width: 10px;
            margin: 0;
        }
        QScrollBar::handle:vertical {
            background: #3A3B40;
            min-height: 24px;
            border-radius: 4px;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0;
        }
        QCheckBox::indicator {
            width: 15px;
            height: 15px;
        }
        QCheckBox::indicator:unchecked {
            background-color: #121316;
            border: 1px solid #47484D;
            border-radius: 3px;
        }
        QCheckBox::indicator:checked {
            background-color: #D8B42E;
            border: 1px solid #D8B42E;
            border-radius: 3px;
        }
        QToolTip {
            background-color: #202126;
            color: #E8E8EA;
            border: 1px solid #393A3F;
            padding: 5px;
        }
    """)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Job Email Manager")
    app.setOrganizationName("JobEmailManager")
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    icon_path = base_dir / "assets" / "icons" / "app_icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    apply_theme(app)
    controller = JobEmailApplication()
    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
