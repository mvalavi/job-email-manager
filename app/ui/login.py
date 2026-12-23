from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
)
from app.ui.theme import set_primary_button


class LoginDialog(QDialog):
    def __init__(self, security, database, logger) -> None:
        super().__init__()
        self.security = security
        self.database = database
        self.logger = logger
        self.setWindowTitle("Job Email Manager")
        self.setFixedSize(420, 290)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 35, 40, 35)
        layout.setSpacing(12)

        title = QLabel("Create Master Password" if not security.is_initialized() else "Unlock Application")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: 600; color: #E2C03B;")
        layout.addWidget(title)

        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Master password")
        layout.addWidget(self.password)

        self.confirm = None
        if not security.is_initialized():
            self.confirm = QLineEdit()
            self.confirm.setEchoMode(QLineEdit.Password)
            self.confirm.setPlaceholderText("Confirm master password")
            layout.addWidget(self.confirm)

        layout.addWidget(QLabel("Your Gmail password is never used here."))
        self.action = QPushButton("Create Vault" if not security.is_initialized() else "Unlock")
        self.action.setMinimumHeight(42)
        set_primary_button(self.action)
        self.action.clicked.connect(self._submit)
        layout.addWidget(self.action)

    def _submit(self) -> None:
        password = self.password.text()
        if not self.security.is_initialized():
            if password != (self.confirm.text() if self.confirm else ""):
                QMessageBox.warning(self, "Password mismatch", "The two passwords do not match.")
                return
            try:
                self.security.create_master_password(password)
                self.database.execute(
                    "INSERT INTO settings(setting_key, setting_value) VALUES ('inactivity_minutes', '15') "
                    "ON CONFLICT(setting_key) DO NOTHING"
                )
                self.logger.log("INFO", "SETUP", "Master password vault created.", self.database)
                self.accept()
            except ValueError as error:
                QMessageBox.warning(self, "Invalid password", str(error))
            return
        if self.security.unlock(password):
            self.logger.log("INFO", "LOGIN", "Application unlocked.", self.database)
            self.accept()
        else:
            self.logger.log("WARNING", "FAILED_LOGIN", "Incorrect master password.", self.database)
            QMessageBox.warning(self, "Login failed", "Incorrect master password.")
