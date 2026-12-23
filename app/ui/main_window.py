import sys
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QStackedWidget, QDialog,
)

from config.constants import APP_NAME, APP_VERSION
from app.ui.pages import DashboardPage, TemplatesPage, AttachmentsPage, ComposerPage
from app.ui.pages2 import HistoryPage, LogsPage, SettingsPage
from app.ui.login import LoginDialog
from app.ui.theme import set_primary_button


class MainWindow(QMainWindow):
    def __init__(self, config, database, logger, security) -> None:
        super().__init__()
        self.config = config
        self.database = database
        self.logger = logger
        self.security = security
        self.setWindowTitle(APP_NAME)
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        icon_path = base_dir / "assets" / "icons" / "app_icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1440, 900)
        self.setMinimumSize(1366, 768)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(230)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(14, 18, 14, 18)
        sidebar_layout.setSpacing(6)
        brand = QLabel(APP_NAME)
        brand.setStyleSheet(
            "color: #D8B42E; font-size: 15px; font-weight: 700; "
            "letter-spacing: 2px; padding: 8px;"
        )
        sidebar_layout.addWidget(brand)

        self.stack = QStackedWidget()
        from app.integrations.gmail_client import GmailClient
        gmail = GmailClient(security)

        self.composer = ComposerPage(config, database, logger, security)
        self.dashboard = DashboardPage(database, gmail, lambda: self.navigate(1))
        self.templates = TemplatesPage(database, logger)
        self.attachments = AttachmentsPage(config, database, logger)
        self.history = HistoryPage(database)
        self.logs = LogsPage(database)
        self.settings = SettingsPage(config, database, logger, security, self.on_storage_changed)
        self.pages = [
            self.dashboard,
            self.composer,
            self.templates,
            self.attachments,
            self.history,
            self.logs,
            self.settings,
        ]
        for page in self.pages:
            self.stack.addWidget(page)

        names = [
            "Dashboard",
            "Compose Email",
            "Templates",
            "Attachments",
            "Email History",
            "Application Logs",
            "Settings",
        ]
        self.nav_buttons = []
        for index, name in enumerate(names):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setMinimumHeight(42)
            button.setProperty("navigationItem", True)
            button.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            sidebar_layout.addWidget(button)
            self.nav_buttons.append(button)

        sidebar_layout.addStretch()
        sidebar_layout.addWidget(QLabel(f"Version {APP_VERSION}"))
        gmail_label = QLabel("Gmail account")
        gmail_label.setStyleSheet("color: #A1A1AA;")
        sidebar_layout.addWidget(gmail_label)
        lock_button = QPushButton("Lock Application")
        lock_button.setMinimumHeight(38)
        set_primary_button(lock_button)
        lock_button.clicked.connect(self.lock_application)
        sidebar_layout.addWidget(lock_button)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(self.stack)
        self.setCentralWidget(root)

        self.inactivity_timer = QTimer(self)
        self.inactivity_timer.timeout.connect(self.lock_application)
        self.inactivity_timer.start(15 * 60 * 1000)
        self.installEventFilter(self)
        self.navigate(0)
        logger.log("INFO", "STARTUP", "Application started.", database)

    def navigate(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for button_index, button in enumerate(self.nav_buttons):
            button.setChecked(button_index == index)
        page = self.pages[index]
        page.refresh()
        self.reset_inactivity_timer()

    def eventFilter(self, watched, event) -> bool:
        if event.type() in (
            QEvent.Type.MouseMove,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.KeyPress,
        ):
            self.reset_inactivity_timer()
        return super().eventFilter(watched, event)

    def reset_inactivity_timer(self) -> None:
        try:
            row = self.database.query_one(
                "SELECT setting_value FROM settings WHERE setting_key = 'inactivity_minutes'"
            )
            minutes = int(row["setting_value"]) if row and row["setting_value"] else 15
        except (TypeError, ValueError):
            minutes = 15
        self.inactivity_timer.start(max(1, minutes) * 60 * 1000)

    def lock_application(self) -> None:
        self.inactivity_timer.stop()
        self.security.lock()
        self.logger.log("INFO", "LOCK", "Application locked.", self.database)
        self.hide()
        dialog = LoginDialog(self.security, self.database, self.logger)
        if dialog.exec() != QDialog.Accepted:
            self.close()
            return
        self.show()
        self.raise_()
        self.activateWindow()
        self.reset_inactivity_timer()

    def on_storage_changed(self) -> None:
        self.attachments.service.storage_dir = self.config.attachments_dir
