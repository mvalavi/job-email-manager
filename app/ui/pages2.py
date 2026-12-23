import csv
import shutil
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QDoubleValidator
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QLineEdit, QComboBox, QFileDialog, QMessageBox, QFrame,
)
from app.repositories.settings_repository import SettingsRepository
from app.integrations.gmail_client import GmailClient
from app.ui.theme import configure_data_table, set_primary_button


class Page(QWidget):
    def refresh(self) -> None:
        pass


class GmailConnectWorker(QThread):
    connected = Signal()
    failed = Signal(str)

    def __init__(self, gmail: GmailClient, client_secret_file: str) -> None:
        super().__init__()
        self.gmail = gmail
        self.client_secret_file = client_secret_file

    def run(self) -> None:
        try:
            self.gmail.connect(self.client_secret_file)
        except Exception as error:
            self.failed.emit(str(error) or type(error).__name__)
        else:
            self.connected.emit()


class HistoryPage(Page):
    def __init__(self, database) -> None:
        super().__init__()
        self.database = database
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(12)
        header = QHBoxLayout()
        heading = QVBoxLayout()
        title = QLabel("Email History")
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        subtitle = QLabel("Review delivery status and troubleshoot unsuccessful emails.")
        subtitle.setStyleSheet("color: #96979D;")
        heading.addWidget(title)
        heading.addWidget(subtitle)
        header.addLayout(heading)
        export = QPushButton("Export CSV")
        set_primary_button(export)
        export.clicked.connect(self.export_csv)
        header.addWidget(export, alignment=Qt.AlignRight)
        layout.addLayout(header)

        filter_card = QFrame()
        filter_card.setObjectName("contentCard")
        filter_layout = QHBoxLayout(filter_card)
        filter_layout.setContentsMargins(14, 12, 14, 12)
        filter_layout.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search recipient or subject")
        self.search.textChanged.connect(self.refresh)
        self.status = QComboBox()
        self.status.addItems(["All", "Submitted", "Failed", "Pending", "Processing", "Cancelled"])
        self.status.currentTextChanged.connect(self.refresh)
        filter_layout.addWidget(QLabel("Search"))
        filter_layout.addWidget(self.search, 1)
        filter_layout.addWidget(QLabel("Status"))
        filter_layout.addWidget(self.status)
        layout.addWidget(filter_card)
        self.results_label = QLabel("")
        self.results_label.setStyleSheet("color: #96979D; font-size: 10px;")
        layout.addWidget(self.results_label)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Recipient", "Subject", "Date", "Status", "Message ID", "Error"])
        configure_data_table(self.table, [205, 230, 155, 105, 190, 260], 5)
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        search = f"%{self.search.text().strip()}%"
        status = self.status.currentText()
        if status == "All":
            rows = self.database.query(
                "SELECT * FROM email_history WHERE recipient_email LIKE ? OR subject LIKE ? "
                "ORDER BY created_at DESC",
                (search, search),
            )
        else:
            rows = self.database.query(
                "SELECT * FROM email_history WHERE status = ? AND (recipient_email LIKE ? OR subject LIKE ?) "
                "ORDER BY created_at DESC",
                (status, search, search),
            )
        self.results_label.setText(f"{len(rows)} email record{'s' if len(rows) != 1 else ''}")
        self.table.clearContents()
        self.table.clearSpans()
        self.table.setRowCount(len(rows) if rows else 1)
        if not rows:
            self.table.setSpan(0, 0, 1, 6)
            empty = QTableWidgetItem("No matching email history.")
            empty.setForeground(QColor("#96979D"))
            self.table.setItem(0, 0, empty)
            return
        for row_index, row in enumerate(rows):
            values = (
                row["recipient_email"], row["subject"], row["created_at"], row["status"],
                row["gmail_message_id"] or "", row["error_message"] or "",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(row_index, column, item)
            status_item = self.table.item(row_index, 3)
            status_color = {
                "Submitted": "#79D694",
                "Failed": "#F17C78",
                "Processing": "#E2C03B",
                "Pending": "#A5A5AB",
                "Cancelled": "#A5A5AB",
            }.get(row["status"], "#E8E8EA")
            status_item.setForeground(QColor(status_color))

    def export_csv(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(self, "Export history", "email_history.csv", "CSV (*.csv)")
        if not file_name:
            return
        rows = self.database.query("SELECT * FROM email_history ORDER BY created_at DESC")
        with open(file_name, "w", newline="", encoding="utf-8") as output:
            writer = csv.writer(output)
            writer.writerow(["Recipient", "Subject", "Date", "Status", "Message ID", "Error"])
            for row in rows:
                writer.writerow([row["recipient_email"], row["subject"], row["created_at"], row["status"],
                                 row["gmail_message_id"] or "", row["error_message"] or ""])


class LogsPage(Page):
    def __init__(self, database) -> None:
        super().__init__()
        self.database = database
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(12)
        title = QLabel("Application Logs")
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        layout.addWidget(title)
        subtitle = QLabel("Recent application events and diagnostics.")
        subtitle.setStyleSheet("color: #96979D;")
        layout.addWidget(subtitle)

        filter_card = QFrame()
        filter_card.setObjectName("contentCard")
        filter_layout = QHBoxLayout(filter_card)
        filter_layout.setContentsMargins(14, 12, 14, 12)
        filter_layout.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search events or messages")
        self.search.textChanged.connect(self.refresh)
        self.level = QComboBox()
        self.level.addItems(["All levels", "INFO", "WARNING", "ERROR", "DEBUG"])
        self.level.currentTextChanged.connect(self.refresh)
        filter_layout.addWidget(QLabel("Search"))
        filter_layout.addWidget(self.search, 1)
        filter_layout.addWidget(QLabel("Level"))
        filter_layout.addWidget(self.level)
        layout.addWidget(filter_card)
        self.results_label = QLabel("")
        self.results_label.setStyleSheet("color: #96979D; font-size: 10px;")
        layout.addWidget(self.results_label)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Time", "Level", "Event", "Message"])
        configure_data_table(self.table, [165, 105, 200, 500], 3)
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        clauses = []
        parameters = []
        selected_level = self.level.currentText()
        if selected_level != "All levels":
            clauses.append("log_level = ?")
            parameters.append(selected_level)
        search = self.search.text().strip()
        if search:
            clauses.append("(log_level LIKE ? OR event_type LIKE ? OR message LIKE ?)")
            parameters.extend([f"%{search}%"] * 3)
        where = f"WHERE {' AND '.join(clauses)} " if clauses else ""
        rows = self.database.query(
            f"SELECT * FROM application_logs {where}ORDER BY created_at DESC LIMIT 500",
            tuple(parameters),
        )
        self.results_label.setText(f"{len(rows)} recent log entr{'y' if len(rows) == 1 else 'ies'}")
        self.table.clearContents()
        self.table.clearSpans()
        self.table.setRowCount(len(rows) if rows else 1)
        if not rows:
            self.table.setSpan(0, 0, 1, 4)
            empty = QTableWidgetItem("No matching log entries.")
            empty.setForeground(QColor("#96979D"))
            self.table.setItem(0, 0, empty)
            return
        for index, row in enumerate(rows):
            values = (row["created_at"], row["log_level"], row["event_type"], row["message"])
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(index, column, item)
            level_item = self.table.item(index, 1)
            level_color = {
                "ERROR": "#F17C78",
                "WARNING": "#E2C03B",
                "INFO": "#79D694",
                "DEBUG": "#A5A5AB",
            }.get(row["log_level"], "#E8E8EA")
            level_item.setForeground(QColor(level_color))


class SettingsPage(Page):
    def __init__(self, config, database, logger, security, storage_changed=None) -> None:
        super().__init__()
        self.config = config
        self.database = database
        self.logger = logger
        self.security = security
        self.storage_changed = storage_changed
        self.settings = SettingsRepository(database)
        self.gmail = GmailClient(security)
        self.oauth_worker = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)
        heading = QLabel("Settings")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        layout.addWidget(heading)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)

        gmail_card, gmail_layout = self._create_card("Gmail account")
        self.gmail_status = QLabel(self.gmail.status())
        self.gmail_status.setStyleSheet("color: #C6A92E;")
        gmail_layout.addWidget(self.gmail_status)

        oauth_path_row = QHBoxLayout()
        oauth_path_row.addWidget(QLabel("OAuth client JSON"))
        self.oauth_client_path = QLineEdit(
            self.settings.get("gmail_oauth_client_file", "")
        )
        self.oauth_client_path.setReadOnly(True)
        self.oauth_client_path.setPlaceholderText("Choose your Google Desktop app client JSON")
        oauth_path_row.addWidget(self.oauth_client_path, 1)
        browse_oauth = QPushButton("Browse")
        browse_oauth.setFixedWidth(90)
        browse_oauth.clicked.connect(self.choose_oauth_file)
        oauth_path_row.addWidget(browse_oauth)
        gmail_layout.addLayout(oauth_path_row)
        oauth_hint = QLabel("Saved locally and reused whenever you reconnect Gmail.")
        oauth_hint.setStyleSheet("color: #96979D; font-size: 9px;")
        gmail_layout.addWidget(oauth_hint)

        gmail_actions = QHBoxLayout()
        connect = QPushButton("Connect Gmail Account")
        connect.setFixedWidth(180)
        set_primary_button(connect)
        connect.clicked.connect(self.connect_gmail)
        self.gmail_connect_button = connect
        disconnect = QPushButton("Disconnect Gmail")
        disconnect.setFixedWidth(150)
        disconnect.clicked.connect(self.disconnect_gmail)
        self.gmail_disconnect_button = disconnect
        test = QPushButton("Check Authorization")
        test.setFixedWidth(170)
        test.clicked.connect(self.test_gmail)
        self.gmail_test_button = test
        gmail_actions.addWidget(connect)
        gmail_actions.addWidget(disconnect)
        gmail_actions.addWidget(test)
        gmail_actions.addStretch()
        gmail_layout.addLayout(gmail_actions)

        email_card, email_layout = self._create_card("Email sending")
        delay_row = QHBoxLayout()
        delay_row.addWidget(QLabel("Sending delay"))
        self.delay = QLineEdit(self.settings.get("sending_delay_seconds", "0.1"))
        self.delay.setValidator(QDoubleValidator(0.0, 3600.0, 3, self.delay))
        self.delay.setFixedWidth(100)
        delay_row.addWidget(self.delay)
        delay_row.addWidget(QLabel("seconds between messages"))
        save = QPushButton("Save Settings")
        save.setFixedWidth(150)
        set_primary_button(save)
        save.clicked.connect(self.save_settings)
        delay_row.addStretch()
        email_layout.addLayout(delay_row)
        cards_row.addWidget(gmail_card, 3)
        cards_row.addWidget(email_card, 2)
        layout.addLayout(cards_row)

        storage_card, storage_layout = self._create_card("Application storage")
        storage_row = QHBoxLayout()
        storage_row.addWidget(QLabel("Data folder"))
        self.storage_location = QLineEdit(str(config.data_dir))
        self.storage_location.setReadOnly(True)
        storage_row.addWidget(self.storage_location, 1)
        change_location = QPushButton("Move Data")
        change_location.setFixedWidth(140)
        change_location.clicked.connect(self.choose_data_location)
        storage_row.addWidget(change_location)
        storage_layout.addLayout(storage_row)
        storage_note = QLabel(
            "The original data is kept as a backup. The master password is never stored in plaintext."
        )
        storage_note.setStyleSheet("color: #96979D;")
        storage_layout.addWidget(storage_note)
        layout.addWidget(storage_card)

        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(save)
        layout.addLayout(footer)
        layout.addStretch()

    def _create_card(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("settingsCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(12)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 14px; font-weight: 600;")
        card_layout.addWidget(heading)
        return card, card_layout

    def choose_data_location(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Choose a drive or folder for application data")
        if not selected:
            return
        source = self.config.data_dir.resolve()
        destination = (Path(selected) / "JobEmailManager").resolve()
        if source == destination:
            QMessageBox.information(self, "Storage location", "Application data is already stored there.")
            return
        if source in destination.parents or destination in source.parents:
            QMessageBox.warning(
                self,
                "Invalid storage location",
                "Choose a location outside the current application data folder.",
            )
            return
        if destination.exists() and any(destination.iterdir()):
            QMessageBox.warning(
                self,
                "Folder is not empty",
                f"The destination must be empty:\n{destination}",
            )
            return
        if QMessageBox.question(
            self,
            "Move application data",
            f"Copy the database, encrypted vault, attachments, and logs to:\n{destination}\n\n"
            "The original data will be kept as a backup.",
        ) != QMessageBox.Yes:
            return
        try:
            self._copy_data_to(destination, source)
            self.storage_location.setText(str(self.config.data_dir))
            if self.storage_changed:
                self.storage_changed()
            self.logger.log("INFO", "STORAGE_MOVED", f"Application data copied to {destination}", self.database)
            QMessageBox.information(
                self,
                "Storage location updated",
                f"Application data is now stored in:\n{destination}\n\n"
                "The old data remains in its original location as a backup.",
            )
        except (OSError, sqlite3.Error, ValueError) as error:
            QMessageBox.critical(self, "Could not move application data", str(error))

    def _copy_data_to(self, destination: Path, source: Path) -> None:
        destination.mkdir(parents=True, exist_ok=True)
        for directory_name in ("attachments", "logs", "vault"):
            source_dir = source / directory_name
            destination_dir = destination / directory_name
            if source_dir.exists():
                shutil.copytree(source_dir, destination_dir, dirs_exist_ok=True)
            else:
                destination_dir.mkdir(parents=True, exist_ok=True)

        destination_database = destination / "database" / "job_email_manager.sqlite3"
        destination_database.parent.mkdir(parents=True, exist_ok=True)
        target_connection = sqlite3.connect(str(destination_database))
        try:
            self.database.connection.commit()
            self.database.connection.backup(target_connection)
            target_connection.row_factory = sqlite3.Row
            attachments = target_connection.execute("SELECT id, file_path FROM attachments").fetchall()
            old_attachment_dir = (source / "attachments").resolve()
            new_attachment_dir = destination / "attachments"
            for attachment in attachments:
                old_path = Path(attachment["file_path"])
                try:
                    relative_path = old_path.resolve().relative_to(old_attachment_dir)
                except ValueError:
                    relative_path = Path(old_path.name)
                target_connection.execute(
                    "UPDATE attachments SET file_path = ? WHERE id = ?",
                    (str(new_attachment_dir / relative_path), attachment["id"]),
                )
            target_connection.commit()
        finally:
            target_connection.close()

        self.config.set_data_dir(destination)
        self.database.relocate(self.config.database_path)
        self.logger.relocate(self.config.log_path)

    def connect_gmail(self) -> None:
        if self.oauth_worker and self.oauth_worker.isRunning():
            return
        file_name = self.oauth_client_path.text().strip()
        if not file_name or not Path(file_name).is_file():
            QMessageBox.warning(
                self,
                "OAuth client file required",
                "Choose a valid Google Desktop app OAuth JSON file using Browse before connecting.",
            )
            return
        self.gmail_status.setText("Complete Google sign-in in the browser (2-minute timeout).")
        self.gmail_connect_button.setEnabled(False)
        self.gmail_disconnect_button.setEnabled(False)
        self.gmail_test_button.setEnabled(False)
        self.oauth_worker = GmailConnectWorker(self.gmail, file_name)
        self.oauth_worker.connected.connect(self.gmail_connected)
        self.oauth_worker.failed.connect(self.gmail_connection_failed)
        self.oauth_worker.finished.connect(self.gmail_oauth_finished)
        self.oauth_worker.finished.connect(self.oauth_worker.deleteLater)
        self.oauth_worker.start()

    def choose_oauth_file(self) -> None:
        current_path = self.oauth_client_path.text().strip()
        starting_directory = str(Path(current_path).parent) if current_path else ""
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            "Choose Google Desktop app OAuth JSON",
            starting_directory,
            "JSON files (*.json)",
        )
        if not file_name:
            return
        selected_path = str(Path(file_name).resolve())
        self.settings.set("gmail_oauth_client_file", selected_path)
        self.oauth_client_path.setText(selected_path)

    def gmail_connected(self) -> None:
        self.gmail_status.setText("Connected (Gmail send permission)")
        self.logger.log("INFO", "GMAIL_CONNECTED", "Gmail send authorization completed.", self.database)

    def gmail_connection_failed(self, error_message: str) -> None:
        self.gmail_status.setText("Connection failed")
        self.logger.log("WARNING", "GMAIL_CONNECTION_FAILED", "Gmail OAuth authorization failed.", self.database)
        QMessageBox.critical(
            self,
            "Gmail connection failed",
            f"{error_message}\n\n"
            "Confirm that the JSON is for an OAuth Desktop app and, if the consent screen is in Testing, "
            "that this Google account is listed as a test user.",
        )

    def gmail_oauth_finished(self) -> None:
        self.gmail_connect_button.setEnabled(True)
        self.gmail_disconnect_button.setEnabled(True)
        self.gmail_test_button.setEnabled(True)
        self.oauth_worker = None

    def disconnect_gmail(self) -> None:
        self.gmail.disconnect()
        self.gmail_status.setText("Not connected")
        self.logger.log("INFO", "GMAIL_DISCONNECTED", "Gmail account disconnected.", self.database)

    def test_gmail(self) -> None:
        try:
            status = self.gmail.test_connection()
            QMessageBox.information(self, "Gmail authorization", status)
        except Exception as error:
            QMessageBox.critical(self, "Gmail test failed", str(error))

    def save_settings(self) -> None:
        try:
            delay = float(self.delay.text())
            if not 0 <= delay <= 3600:
                raise ValueError
            self.settings.set("sending_delay_seconds", format(delay, "g"))
            self.settings.set("gmail_oauth_client_file", self.oauth_client_path.text().strip())
            QMessageBox.information(self, "Settings", "Settings saved.")
        except ValueError:
            QMessageBox.warning(
                self,
                "Settings",
                "Sending delay must be a number from 0 to 3600 seconds.",
            )
