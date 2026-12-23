from PySide6.QtWidgets import QDialog

from config.app_config import AppConfig
from app.core.database import Database
from app.core.logger import AppLogger
from app.core.security import SecurityManager
from app.ui.login import LoginDialog
from app.ui.main_window import MainWindow


class JobEmailApplication:
    def __init__(self) -> None:
        self.config = AppConfig()
        self.database = Database(self.config.database_path)
        self.logger = AppLogger(self.config.log_path)
        self.security = SecurityManager(self.config)
        self.window = None

    def start(self) -> None:
        dialog = LoginDialog(self.security, self.database, self.logger)
        if dialog.exec() != QDialog.Accepted:
            raise SystemExit(0)
        self.window = MainWindow(self.config, self.database, self.logger, self.security)
        self.window.show()
