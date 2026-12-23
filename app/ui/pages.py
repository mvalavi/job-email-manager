import csv
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QDialog, QFormLayout, QLineEdit, QTextEdit, QComboBox,
    QFileDialog, QMessageBox, QProgressBar, QSpinBox, QCheckBox, QFrame, QScrollArea,
    QStackedWidget, QSizePolicy,
)

from app.repositories.template_repository import TemplateRepository
from app.repositories.attachment_repository import AttachmentRepository
from app.repositories.settings_repository import SettingsRepository
from app.services.template_service import TemplateService
from app.services.recipient_service import RecipientService
from app.services.attachment_service import AttachmentService
from app.services.email_service import EmailService
from app.ui.theme import configure_data_table, set_primary_button


class Page(QWidget):
    def refresh(self) -> None:
        pass


class DashboardPage(Page):
    def __init__(self, database, gmail, on_compose) -> None:
        super().__init__()
        self.database = database
        self.gmail = gmail
        self.on_compose = on_compose
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(14)
        header = QHBoxLayout()
        heading = QVBoxLayout()
        title = QLabel("Dashboard")
        title.setStyleSheet("font-size: 24px; font-weight: 700;")
        subtitle = QLabel("A quick overview of your email activity.")
        subtitle.setStyleSheet("color: #96979D;")
        heading.addWidget(title)
        heading.addWidget(subtitle)
        header.addLayout(heading)
        self.compose_button = QPushButton("+ Compose Email")
        set_primary_button(self.compose_button)
        self.compose_button.clicked.connect(on_compose)
        header.addWidget(self.compose_button, alignment=Qt.AlignRight)
        layout.addLayout(header)
        self.cards_layout = QHBoxLayout()
        self.cards_layout.setSpacing(14)
        layout.addLayout(self.cards_layout)
        activity_heading = QLabel("Recent activity")
        activity_heading.setStyleSheet("font-size: 17px; font-weight: 600; padding-top: 6px;")
        layout.addWidget(activity_heading)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Recipient", "Subject", "Date", "Status"])
        configure_data_table(self.table, [240, 360, 180, 110], 1)
        layout.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        for i in reversed(range(self.cards_layout.count())):
            item = self.cards_layout.takeAt(i)
            if item.widget():
                item.widget().deleteLater()
        total = self.database.query_one("SELECT COUNT(*) AS c FROM email_history")["c"]
        submitted = self.database.query_one("SELECT COUNT(*) AS c FROM email_history WHERE status = 'Submitted'")["c"]
        failed = self.database.query_one("SELECT COUNT(*) AS c FROM email_history WHERE status = 'Failed'")["c"]
        templates = self.database.query_one("SELECT COUNT(*) AS c FROM email_templates WHERE is_active = 1")["c"]
        values = [("Emails sent", total), ("Submitted", submitted), ("Failed", failed), ("Templates", templates)]
        for title, value in values:
            card = QFrame()
            card.setObjectName("contentCard")
            card.setMinimumHeight(112)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(18, 14, 18, 14)
            card_layout.setSpacing(6)
            label = QLabel(title.upper())
            label.setStyleSheet("color: #A5A5AB; font-size: 10px; font-weight: 600;")
            card_layout.addWidget(label)
            number = QLabel(str(value))
            number.setStyleSheet("color: #E2C03B; font-size: 28px; font-weight: 700;")
            card_layout.addWidget(number)
            self.cards_layout.addWidget(card)
        rows = self.database.query(
            "SELECT recipient_email, subject, created_at, status FROM email_history ORDER BY created_at DESC LIMIT 10"
        )
        self.table.clearContents()
        self.table.clearSpans()
        self.table.setRowCount(len(rows) if rows else 1)
        if not rows:
            self.table.setSpan(0, 0, 1, 4)
            empty = QTableWidgetItem("No email activity yet. Sent emails will appear here.")
            empty.setForeground(QColor("#96979D"))
            self.table.setItem(0, 0, empty)
            return
        for row_index, row in enumerate(rows):
            values = (row["recipient_email"], row["subject"], row["created_at"], row["status"])
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setToolTip(str(value))
                self.table.setItem(row_index, column, item)
            status_item = self.table.item(row_index, 3)
            status_item.setForeground(
                QColor("#79D694" if row["status"] == "Submitted" else "#F17C78" if row["status"] == "Failed" else "#E2C03B")
            )


class TemplateDialog(QDialog):
    def __init__(self, template=None) -> None:
        super().__init__()
        self.setWindowTitle("Template")
        self.setMinimumSize(640, 560)
        layout = QFormLayout(self)
        self.name = QLineEdit(template.template_name if template else "")
        self.description = QLineEdit(template.description if template else "")
        self.subject = QLineEdit(template.subject if template else "")
        self.body_format = QComboBox()
        self.body_format.addItems(["html", "plain"])
        if template:
            self.body_format.setCurrentText(template.body_format)
        self.body = QTextEdit(template.body if template else "")
        layout.addRow("Name", self.name)
        layout.addRow("Description", self.description)
        layout.addRow("Subject", self.subject)
        layout.addRow("Format", self.body_format)
        layout.addRow("Body", self.body)
        buttons = QHBoxLayout()
        save = QPushButton("Save")
        cancel = QPushButton("Cancel")
        save.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addRow(buttons)

    def values(self):
        return (
            self.name.text().strip(),
            self.description.text().strip(),
            self.subject.text().strip(),
            self.body.toPlainText(),
            self.body_format.currentText(),
        )


class TemplatesPage(Page):
    def __init__(self, database, logger) -> None:
        super().__init__()
        self.repo = TemplateRepository(database)
        self.logger = logger
        self.database = database
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
        header = QHBoxLayout()
        title = QLabel("Email Templates")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        header.addWidget(title)
        new_button = QPushButton("+ New Template")
        new_button.setFixedWidth(150)
        set_primary_button(new_button)
        new_button.clicked.connect(self.create_template)
        header.addWidget(new_button, alignment=Qt.AlignRight)
        layout.addLayout(header)
        subtitle = QLabel("Manage reusable messages and choose a default for new emails.")
        subtitle.setStyleSheet("color: #96979D;")
        layout.addWidget(subtitle)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 8, 8, 8)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_widget)
        layout.addWidget(self.scroll)
        self.refresh()

    def refresh(self) -> None:
        templates = self.repo.list_templates()
        self._clear_items()
        if not templates:
            self._add_empty_state("No templates yet", "Create a template to start composing application emails.")
            return
        for template in templates:
            self.list_layout.addWidget(self._template_card(template))
        self.list_layout.addStretch()

    def _clear_items(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _add_empty_state(self, title: str, message: str) -> None:
        card = QFrame()
        card.setObjectName("contentCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 20, 22, 20)
        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 16px; font-weight: 600;")
        message_label = QLabel(message)
        message_label.setStyleSheet("color: #96979D;")
        card_layout.addWidget(title_label)
        card_layout.addWidget(message_label)
        self.list_layout.addWidget(card)
        self.list_layout.addStretch()

    def _template_card(self, template) -> QFrame:
        card = QFrame()
        card.setObjectName("contentCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(16)

        details = QVBoxLayout()
        details.setSpacing(5)
        title_row = QHBoxLayout()
        name = QLabel(template.template_name)
        name.setStyleSheet("font-size: 15px; font-weight: 600;")
        title_row.addWidget(name)
        if template.is_default:
            badge = QLabel("DEFAULT")
            badge.setStyleSheet(
                "color: #E2C03B; background: #29271F; border: 1px solid #635322; "
                "border-radius: 8px; padding: 2px 7px; font-size: 9px; font-weight: 600;"
            )
            title_row.addWidget(badge)
        title_row.addStretch()
        details.addLayout(title_row)

        description = template.description or "No description"
        description_label = QLabel(description)
        description_label.setStyleSheet("color: #96979D;")
        description_label.setWordWrap(True)
        details.addWidget(description_label)
        subject_label = QLabel(f"Subject  {template.subject or '(empty)'}")
        subject_label.setStyleSheet("color: #C7C7CA;")
        subject_label.setWordWrap(True)
        details.addWidget(subject_label)
        metadata = QLabel(f"Version {template.version_number}  ·  {template.body_format.upper()}")
        metadata.setStyleSheet("color: #85868C; font-size: 9px;")
        details.addWidget(metadata)
        row.addLayout(details, 1)

        actions = QVBoxLayout()
        edit = QPushButton("Edit")
        edit.setFixedWidth(100)
        edit.clicked.connect(lambda checked=False, t=template: self.edit_template(t.id))
        default = QPushButton("Default" if template.is_default else "Set default")
        default.setFixedWidth(100)
        default.setEnabled(not template.is_default)
        default.clicked.connect(lambda checked=False, t=template: self.set_default(t.id))
        actions.addWidget(edit)
        actions.addWidget(default)
        row.addLayout(actions)
        return card

    def create_template(self) -> None:
        dialog = TemplateDialog()
        if dialog.exec() == QDialog.Accepted:
            name, description, subject, body, body_format = dialog.values()
            if not name:
                QMessageBox.warning(self, "Validation", "Template name is required.")
                return
            self.repo.create(name, description, subject, body, body_format)
            self.logger.log("INFO", "TEMPLATE_CREATED", f"Created template {name}", self.database)
            self.refresh()

    def edit_template(self, template_id: int) -> None:
        template = self.repo.get(template_id)
        dialog = TemplateDialog(template)
        if dialog.exec() == QDialog.Accepted:
            name, description, subject, body, body_format = dialog.values()
            self.repo.update(template_id, name, description, subject, body, body_format)
            self.logger.log("INFO", "TEMPLATE_MODIFIED", f"Modified template {name}", self.database)
            self.refresh()

    def set_default(self, template_id: int) -> None:
        self.repo.set_default(template_id)
        self.logger.log("INFO", "DEFAULT_TEMPLATE", f"Selected template {template_id} as default", self.database)
        self.refresh()


class AttachmentsPage(Page):
    def __init__(self, config, database, logger) -> None:
        super().__init__()
        self.database = database
        self.logger = logger
        self.repo = AttachmentRepository(database)
        self.service = AttachmentService(config.attachments_dir, self.repo)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
        header = QHBoxLayout()
        title = QLabel("Attachments")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        header.addWidget(title)
        upload = QPushButton("+ Upload Attachment")
        upload.setFixedWidth(165)
        set_primary_button(upload)
        upload.clicked.connect(self.upload)
        header.addWidget(upload, alignment=Qt.AlignRight)
        layout.addLayout(header)
        subtitle = QLabel("Your saved files, ready to attach to an application email.")
        subtitle.setStyleSheet("color: #96979D;")
        layout.addWidget(subtitle)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 8, 8, 8)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_widget)
        layout.addWidget(self.scroll)
        self.refresh()

    def refresh(self) -> None:
        attachments = self.repo.list()
        if attachments and not self.repo.get_default():
            self.repo.set_default(attachments[0].id)
            attachments = self.repo.list()
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not attachments:
            self._add_empty_state()
            return
        for attachment in attachments:
            self.list_layout.addWidget(self._attachment_card(attachment))
        self.list_layout.addStretch()

    def _add_empty_state(self) -> None:
        card = QFrame()
        card.setObjectName("contentCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(22, 20, 22, 20)
        title = QLabel("No attachments yet")
        title.setStyleSheet("font-size: 16px; font-weight: 600;")
        message = QLabel("Upload a resume or other file to make it available while composing.")
        message.setStyleSheet("color: #96979D;")
        card_layout.addWidget(title)
        card_layout.addWidget(message)
        self.list_layout.addWidget(card)
        self.list_layout.addStretch()

    def _attachment_card(self, attachment) -> QFrame:
        card = QFrame()
        card.setObjectName("contentCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(18, 14, 18, 14)
        row.setSpacing(16)

        file_type = QLabel(attachment.file_type.upper())
        file_type.setAlignment(Qt.AlignCenter)
        file_type.setFixedSize(54, 46)
        file_type.setStyleSheet(
            "color: #E2C03B; background: #29271F; border: 1px solid #635322; "
            "border-radius: 7px; font-size: 10px; font-weight: 700;"
        )
        row.addWidget(file_type)

        details = QVBoxLayout()
        details.setSpacing(5)
        name = QLabel(attachment.original_file_name)
        name.setStyleSheet("font-size: 15px; font-weight: 600;")
        name.setWordWrap(True)
        details.addWidget(name)
        size = attachment.file_size / (1024 * 1024)
        size_text = f"{size:.2f} MB" if size >= 1 else f"{attachment.file_size / 1024:.1f} KB"
        metadata = QLabel(f"{attachment.file_type.upper()}  ·  {size_text}")
        metadata.setStyleSheet("color: #96979D;")
        details.addWidget(metadata)
        if attachment.is_default:
            badge = QLabel("DEFAULT ATTACHMENT")
            badge.setStyleSheet("color: #E2C03B; font-size: 9px; font-weight: 600;")
            details.addWidget(badge)
        row.addLayout(details, 1)

        actions = QVBoxLayout()
        default = QPushButton("Default" if attachment.is_default else "Set default")
        default.setFixedWidth(110)
        default.setEnabled(not attachment.is_default)
        default.clicked.connect(lambda checked=False, a=attachment: self.set_default(a.id))
        delete = QPushButton("Delete")
        delete.setFixedWidth(110)
        delete.clicked.connect(lambda checked=False, a=attachment: self.delete_attachment(a))
        actions.addWidget(default)
        actions.addWidget(delete)
        row.addLayout(actions)
        return card

    def upload(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, "Select attachment")
        if file_name:
            try:
                self.service.import_attachment(file_name)
                self.logger.log("INFO", "ATTACHMENT_UPLOADED", f"Uploaded {Path(file_name).name}", self.database)
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Attachment error", str(error))

    def set_default(self, attachment_id: int) -> None:
        self.repo.set_default(attachment_id)
        self.refresh()

    def delete_attachment(self, attachment) -> None:
        if QMessageBox.question(self, "Delete attachment", f"Delete {attachment.original_file_name}?") == QMessageBox.Yes:
            self.repo.delete(attachment.id)
            self.logger.log("INFO", "ATTACHMENT_DELETED", f"Deleted {attachment.original_file_name}", self.database)
            self.refresh()


class SendWorker(QThread):
    progress = Signal(int, int, int, int, str)
    finished_batch = Signal()

    def __init__(self, email_service, recipients, subject, body, body_format, attachments,
                 template_id, template_version_id, database, delay_seconds,
                 template_service, job_role="", sender_name="", recipient_job_roles=None) -> None:
        super().__init__()
        self.email_service = email_service
        self.recipients = recipients
        self.subject = subject
        self.body = body
        self.body_format = body_format
        self.attachments = attachments
        self.template_id = template_id
        self.template_version_id = template_version_id
        self.database = database
        self.delay_seconds = delay_seconds
        self.template_service = template_service
        self.job_role = job_role
        self.sender_name = sender_name
        self.recipient_job_roles = recipient_job_roles or {}
        self.cancel_requested = False

    def cancel(self) -> None:
        self.cancel_requested = True

    def run(self) -> None:
        submitted = 0
        failed = 0
        for index, recipient in enumerate(self.recipients):
            if self.cancel_requested:
                break
            self.progress.emit(index + 1, len(self.recipients), submitted, failed, recipient)
            rendered_subject, rendered_body = self.template_service.render(
                self.subject,
                self.body,
                recipient,
                job_role=self.recipient_job_roles.get(recipient, self.job_role),
                sender_name=self.sender_name,
            )
            cursor = self.database.execute(
                """
                INSERT INTO email_history(recipient_email, template_id, template_version_id,
                                          subject, status, created_at)
                VALUES (?, ?, ?, ?, 'Processing', CURRENT_TIMESTAMP)
                """,
                (recipient, self.template_id, self.template_version_id, rendered_subject),
            )
            record_id = cursor.lastrowid
            try:
                message_id = self.email_service.send(
                    recipient, rendered_subject, rendered_body, self.body_format, self.attachments
                )
                submitted += 1
                self.database.execute(
                    "UPDATE email_history SET status = 'Submitted', gmail_message_id = ?, completed_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (message_id, record_id),
                )
            except Exception as error:
                failed += 1
                safe_error = str(error).replace("\n", " ")[:500]
                self.database.execute(
                    "UPDATE email_history SET status = 'Failed', error_message = ?, completed_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (safe_error, record_id),
                )
            if self.delay_seconds > 0 and index < len(self.recipients) - 1:
                self.msleep(max(1, int(round(self.delay_seconds * 1000))))
        self.finished_batch.emit()


class ComposerPage(Page):
    def __init__(self, config, database, logger, security) -> None:
        super().__init__()
        self.config = config
        self.database = database
        self.logger = logger
        self.template_repo = TemplateRepository(database)
        self.template_service = TemplateService(self.template_repo)
        self.attachment_repo = AttachmentRepository(database)
        self.recipient_service = RecipientService()
        self.settings = SettingsRepository(database)
        from app.integrations.gmail_client import GmailClient
        from app.services.email_service import EmailService
        self.email_service = EmailService(GmailClient(security))
        self.worker = None
        self.selected_attachment_ids: set[int] = set()
        self.automatically_selected_attachment_ids: set[int] = set()
        self.explicitly_removed_attachment_ids: set[int] = set()
        self.fallback_default_attachment_id = None
        self.loaded_template_id = None
        self.loaded_template_content = None
        self.default_template_id = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)
        title = QLabel("Compose Email")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        layout.addWidget(title)

        form = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(8)
        right = QVBoxLayout()
        right.setSpacing(8)
        left.addWidget(QLabel("Template"))
        self.template_combo = QComboBox()
        self.template_combo.setFixedHeight(36)
        left.addWidget(self.template_combo)
        left.addWidget(QLabel("Default job role"))
        self.job_role = QLineEdit()
        self.job_role.setFixedHeight(36)
        left.addWidget(self.job_role)
        self.custom_job_roles = QCheckBox("Specify a job role per recipient")
        left.addWidget(self.custom_job_roles)

        self.recipient_input_stack = QStackedWidget()
        recipients_page = QWidget()
        recipients_layout = QVBoxLayout(recipients_page)
        recipients_layout.setContentsMargins(0, 0, 0, 0)
        self.recipients_label = QLabel("Recipients")
        recipients_layout.addWidget(self.recipients_label)
        self.recipients = QTextEdit()
        self.recipients.setPlaceholderText("recruiter1@company.com\nrecruiter2@company.com")
        recipients_layout.addWidget(self.recipients, 1)
        self.recipient_input_stack.addWidget(recipients_page)

        self.custom_recipients_panel = QWidget()
        custom_panel_layout = QVBoxLayout(self.custom_recipients_panel)
        custom_panel_layout.setContentsMargins(0, 0, 0, 0)
        custom_panel_layout.setSpacing(6)

        column_headers = QHBoxLayout()
        column_headers.addWidget(QLabel("Email address"), 1)
        column_headers.addWidget(QLabel("Job role"), 1)
        column_headers.addSpacing(32)
        custom_panel_layout.addLayout(column_headers)

        self.custom_recipient_rows = []
        self.custom_rows_scroll = QScrollArea()
        self.custom_rows_scroll.setWidgetResizable(True)
        self.custom_rows_scroll.setMinimumHeight(94)
        self.custom_rows_scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.custom_rows_container = QWidget()
        self.custom_rows_layout = QVBoxLayout(self.custom_rows_container)
        self.custom_rows_layout.setContentsMargins(0, 0, 0, 0)
        self.custom_rows_layout.setSpacing(8)
        self.custom_rows_scroll.setWidget(self.custom_rows_container)
        custom_panel_layout.addWidget(self.custom_rows_scroll, 1)

        self.custom_recipients_hint = QLabel("")
        self.custom_recipients_hint.setStyleSheet("color: #E2C03B; font-size: 9px;")
        self.custom_recipients_hint.setWordWrap(True)
        custom_panel_layout.addWidget(self.custom_recipients_hint)
        add_recipient_row = QPushButton("+ Add recipient")
        add_recipient_row.clicked.connect(self.add_custom_recipient_row)
        custom_panel_layout.addWidget(add_recipient_row, alignment=Qt.AlignLeft)
        self.recipient_input_stack.addWidget(self.custom_recipients_panel)
        self.recipient_input_stack.setMinimumHeight(220)
        self.recipient_input_stack.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        left.addWidget(self.recipient_input_stack, 1)
        self.custom_job_roles.toggled.connect(self.toggle_custom_job_roles)

        right.addWidget(QLabel("Subject"))
        self.subject = QLineEdit()
        right.addWidget(self.subject)
        right.addWidget(QLabel("Email body"))
        self.body = QTextEdit()
        right.addWidget(self.body)
        form.addLayout(left, 1)
        form.addLayout(right, 2)
        layout.addLayout(form)

        attachment_layout = QHBoxLayout()
        attachment_layout.addWidget(QLabel("Attachments"))
        self.attachment_combo = QComboBox()
        add_attachment = QPushButton("Add")
        add_attachment.clicked.connect(self.add_attachment)
        attachment_layout.addWidget(self.attachment_combo)
        attachment_layout.addWidget(add_attachment)
        layout.addLayout(attachment_layout)
        layout.addWidget(QLabel("Attached to this email"))
        self.selected_attachments_scroll = QScrollArea()
        self.selected_attachments_scroll.setWidgetResizable(True)
        self.selected_attachments_scroll.setMaximumHeight(112)
        self.selected_attachments_container = QWidget()
        self.selected_attachments_layout = QVBoxLayout(self.selected_attachments_container)
        self.selected_attachments_layout.setContentsMargins(0, 0, 0, 0)
        self.selected_attachments_layout.setSpacing(5)
        self.selected_attachments_scroll.setWidget(self.selected_attachments_container)
        layout.addWidget(self.selected_attachments_scroll)

        action_layout = QHBoxLayout()
        preview = QPushButton("Preview")
        preview.clicked.connect(self.preview)
        discard = QPushButton("Discard")
        discard.clicked.connect(self.discard)
        send = QPushButton("Send")
        send.setMinimumHeight(42)
        set_primary_button(send)
        send.clicked.connect(self.confirm_send)
        action_layout.addWidget(preview)
        action_layout.addWidget(discard)
        action_layout.addWidget(send)
        layout.addLayout(action_layout)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.status = QLabel("")
        layout.addWidget(self.status)
        self.cancel_button = QPushButton("Cancel remaining")
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(self.cancel_send)
        layout.addWidget(self.cancel_button)

        self.template_combo.currentIndexChanged.connect(self.load_template)
        self.refresh_templates()
        self.refresh_attachments()

    def refresh_templates(self, load_selected: bool = True) -> None:
        selected_template_id = self.template_combo.currentData()
        self.template_combo.blockSignals(True)
        self.template_combo.clear()
        templates = self.template_repo.list_templates()
        default = self.template_repo.get_default()
        self.default_template_id = default.id if default else None
        selected_index = 0
        for index, template in enumerate(templates):
            self.template_combo.addItem(template.template_name, template.id)
            if template.id == selected_template_id:
                selected_index = index
            elif selected_template_id is None and default and template.id == default.id:
                selected_index = index
        self.template_combo.setCurrentIndex(selected_index if templates else -1)
        self.template_combo.blockSignals(False)
        if load_selected:
            self.load_template()

    def refresh(self) -> None:
        previous_default_id = self.default_template_id
        previous_loaded_id = self.loaded_template_id
        previous_loaded_content = self.loaded_template_content
        previous_selected_id = self.template_combo.currentData()
        draft_is_untouched = (
            previous_loaded_content is not None
            and self.subject.text() == previous_loaded_content[0]
            and self.body.toPlainText() == previous_loaded_content[1]
        )
        self.refresh_templates(load_selected=False)
        self.refresh_attachment_options()
        if (
            draft_is_untouched
            and previous_selected_id == previous_default_id
            and self.default_template_id is not None
            and self.default_template_id != previous_default_id
        ):
            new_default_index = self.template_combo.findData(self.default_template_id)
            if new_default_index >= 0:
                self.template_combo.setCurrentIndex(new_default_index)
                return

        selected_id = self.template_combo.currentData()
        if selected_id is None:
            return
        if selected_id != previous_loaded_id:
            if draft_is_untouched or not self.subject.text() and not self.body.toPlainText():
                self.load_template()
            return
        template = self.template_repo.get(selected_id)
        if template and draft_is_untouched and (
            template.subject != previous_loaded_content[0]
            or template.body != previous_loaded_content[1]
        ):
            self.load_template()

    def refresh_attachments(self) -> None:
        self.selected_attachment_ids.clear()
        self.automatically_selected_attachment_ids.clear()
        self.explicitly_removed_attachment_ids.clear()
        self.fallback_default_attachment_id = None
        self.refresh_attachment_options()

    def refresh_attachment_options(self) -> None:
        selected_combo_id = self.attachment_combo.currentData()
        attachments = self.attachment_repo.list()
        available_ids = {attachment.id for attachment in attachments}
        self.selected_attachment_ids.intersection_update(available_ids)
        default = self.attachment_repo.get_default()
        if default:
            self.fallback_default_attachment_id = None
        else:
            default = next(
                (
                    attachment for attachment in attachments
                    if attachment.id == self.fallback_default_attachment_id
                ),
                None,
            )
            if default is None:
                self.fallback_default_attachment_id = None
                default = next(
                    (
                        attachment for attachment in attachments
                        if attachment.id not in self.explicitly_removed_attachment_ids
                    ),
                    None,
                )
                if default:
                    self.fallback_default_attachment_id = default.id
        current_default_id = default.id if default else None
        for automatically_selected_id in self.automatically_selected_attachment_ids.copy():
            if automatically_selected_id != current_default_id:
                self.selected_attachment_ids.discard(automatically_selected_id)
        self.automatically_selected_attachment_ids.clear()
        if default and default.id not in self.explicitly_removed_attachment_ids:
            self.selected_attachment_ids.add(default.id)
            self.automatically_selected_attachment_ids.add(default.id)

        self.attachment_combo.blockSignals(True)
        self.attachment_combo.clear()
        selected_index = 0
        for index, attachment in enumerate(attachments):
            self.attachment_combo.addItem(attachment.original_file_name, attachment.id)
            if attachment.id == selected_combo_id:
                selected_index = index
            elif selected_combo_id is None and default and attachment.id == default.id:
                selected_index = index
        self.attachment_combo.setCurrentIndex(selected_index if attachments else -1)
        self.attachment_combo.blockSignals(False)
        self.update_attachment_label()

    def load_template(self) -> None:
        template_id = self.template_combo.currentData()
        if not template_id:
            return
        template = self.template_repo.get(template_id)
        if template:
            self.subject.setText(template.subject)
            self.body.setPlainText(template.body)
            self.loaded_template_id = template.id
            self.loaded_template_content = (template.subject, template.body)

    def add_attachment(self) -> None:
        attachment_id = self.attachment_combo.currentData()
        if attachment_id:
            self.explicitly_removed_attachment_ids.discard(attachment_id)
            self.automatically_selected_attachment_ids.discard(attachment_id)
            self.selected_attachment_ids.add(attachment_id)
            self.update_attachment_label()

    def remove_attachment(self, attachment_id: int) -> None:
        self.selected_attachment_ids.discard(attachment_id)
        self.automatically_selected_attachment_ids.discard(attachment_id)
        self.explicitly_removed_attachment_ids.add(attachment_id)
        self.update_attachment_label()

    def update_attachment_label(self) -> None:
        while self.selected_attachments_layout.count():
            item = self.selected_attachments_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        attachments = [
            attachment for attachment in self.attachment_repo.list()
            if attachment.id in self.selected_attachment_ids
        ]
        if not attachments:
            empty = QLabel("No attachments selected")
            empty.setStyleSheet("color: #96979D; padding: 6px;")
            self.selected_attachments_layout.addWidget(empty)
            return
        for attachment in attachments:
            row = QFrame()
            row.setObjectName("contentCard")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(10, 5, 10, 5)
            name = QLabel(attachment.original_file_name)
            name.setToolTip(attachment.file_path)
            row_layout.addWidget(name, 1)
            if attachment.is_default or attachment.id in self.automatically_selected_attachment_ids:
                badge = QLabel("DEFAULT")
                badge.setStyleSheet("color: #E2C03B; font-size: 9px; font-weight: 600;")
                row_layout.addWidget(badge)
            remove = QPushButton("Remove")
            remove.setFixedWidth(82)
            remove.clicked.connect(
                lambda checked=False, item_id=attachment.id: self.remove_attachment(item_id)
            )
            row_layout.addWidget(remove)
            self.selected_attachments_layout.addWidget(row)

    def render_current(self, recipient: str, job_role: str | None = None) -> tuple[str, str]:
        return self.template_service.render(
            self.subject.text(),
            self.body.toPlainText(),
            recipient,
            job_role=self.job_role.text() if job_role is None else job_role,
            sender_name=self.settings.get("sender_name", ""),
        )

    def add_custom_recipient_row(self, email_value: str = "") -> None:
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        email = QLineEdit()
        email.setPlaceholderText("name@example.com")
        email.setText(email_value)
        role = QLineEdit()
        role.setPlaceholderText("Job role")
        remove = QPushButton("×")
        remove.setFixedWidth(30)
        row_layout.addWidget(email, 1)
        row_layout.addWidget(role, 1)
        row_layout.addWidget(remove)
        self.custom_rows_layout.addWidget(row)
        row_data = (row, email, role)
        self.custom_recipient_rows.append(row_data)
        remove.clicked.connect(lambda checked=False, data=row_data: self.remove_custom_recipient_row(data))

    def remove_custom_recipient_row(self, row_data) -> None:
        if row_data in self.custom_recipient_rows:
            self.custom_recipient_rows.remove(row_data)
            self.custom_rows_layout.removeWidget(row_data[0])
            row_data[0].deleteLater()

    def clear_custom_recipient_rows(self) -> None:
        for row_data in self.custom_recipient_rows:
            self.custom_rows_layout.removeWidget(row_data[0])
            row_data[0].deleteLater()
        self.custom_recipient_rows.clear()

    def toggle_custom_job_roles(self, enabled: bool) -> None:
        if enabled:
            raw_recipients = self.recipients.toPlainText()
            recipient_values = [
                value.strip()
                for value in raw_recipients.replace(",", "\n").replace(";", "\n").splitlines()
                if value.strip()
            ]
            self.clear_custom_recipient_rows()
            for recipient in recipient_values:
                self.add_custom_recipient_row(recipient)
            if not self.custom_recipient_rows:
                self.add_custom_recipient_row()
            self.custom_recipients_hint.setText(
                "Addresses copied. Enter each role, or leave it blank to use the default role."
            )
            self.recipients.clear()
            self.recipient_input_stack.setCurrentWidget(self.custom_recipients_panel)
        else:
            recipient_values = [
                email_field.text().strip()
                for _, email_field, _ in self.custom_recipient_rows
                if email_field.text().strip()
            ]
            self.clear_custom_recipient_rows()
            self.custom_recipients_hint.clear()
            self.recipients.setPlainText("\n".join(recipient_values))
            self.recipient_input_stack.setCurrentIndex(0)

    def collect_recipients(self) -> tuple[list[str], list[str], list[str], dict[str, str]]:
        if not self.custom_job_roles.isChecked():
            valid, duplicates, invalid = self.recipient_service.parse(self.recipients.toPlainText())
            return valid, duplicates, invalid, {}

        valid = []
        duplicates = []
        invalid = []
        job_roles = {}
        seen = set()
        for _, email_field, role_field in self.custom_recipient_rows:
            raw_email = email_field.text().strip()
            if not raw_email and not role_field.text().strip():
                continue
            row_valid, row_duplicates, row_invalid = self.recipient_service.parse(raw_email)
            if row_invalid or row_duplicates or len(row_valid) != 1:
                invalid.append(raw_email or "(missing email address)")
                continue
            email = row_valid[0]
            normalized = email.lower()
            if normalized in seen:
                duplicates.append(email)
                continue
            seen.add(normalized)
            valid.append(email)
            job_roles[email] = role_field.text().strip() or self.job_role.text()
        return valid, duplicates, invalid, job_roles

    def preview(self) -> None:
        valid, _, invalid, job_roles = self.collect_recipients()
        if not valid:
            QMessageBox.warning(self, "Preview", "Enter at least one valid recipient.")
            return
        recipient = valid[0]
        subject, body = self.render_current(recipient, job_roles.get(recipient))
        unknown = self.template_service.unknown_variables(subject + "\n" + body)
        message = f"Recipient: {recipient}\nSubject: {subject}\n\n{body}"
        if unknown:
            message += "\n\nUnknown variables: " + ", ".join(unknown)
        if invalid:
            message += "\n\nInvalid entries: " + ", ".join(invalid)
        QMessageBox.information(self, "Email Preview", message)

    def discard(self) -> None:
        self.recipients.clear()
        self.custom_job_roles.setChecked(False)
        self.job_role.clear()
        self.subject.clear()
        self.body.clear()
        self.refresh_attachments()
        self.status.setText("Composition discarded.")

    def confirm_send(self) -> None:
        valid, duplicates, invalid, job_roles = self.collect_recipients()
        if not valid:
            QMessageBox.warning(self, "Cannot send", "No valid recipients were found.")
            return
        unknown = self.template_service.unknown_variables(self.subject.text() + "\n" + self.body.toPlainText())
        if unknown:
            QMessageBox.warning(self, "Unknown variables", "Unknown variables: " + ", ".join(unknown))
            return
        confirmation = (
            f"Recipients: {len(valid)} valid"
            f"\nInvalid: {len(invalid)}"
            f"\nDuplicates removed: {len(duplicates)}"
            f"\nSubject: {self.subject.text()}"
            f"\nAttachments: {len(self.selected_attachment_ids)}"
        )
        if QMessageBox.question(self, "Confirm sending", confirmation) != QMessageBox.Yes:
            return
        self.start_send(valid, job_roles)

    def start_send(self, recipients: list[str], recipient_job_roles: dict[str, str] | None = None) -> None:
        self.refresh_attachment_options()
        template_id = self.template_combo.currentData()
        template = self.template_repo.get(template_id) if template_id else None
        template_version_id = None
        if template:
            row = self.database.query_one(
                "SELECT current_version_id FROM email_templates WHERE id = ?", (template_id,)
            )
            template_version_id = row["current_version_id"] if row else None
        attachment_paths = []
        for attachment in self.attachment_repo.list():
            if attachment.id in self.selected_attachment_ids:
                attachment_paths.append(attachment.file_path)
        delay = float(self.settings.get("sending_delay_seconds", "0.1") or "0")
        self.progress.setVisible(True)
        self.progress.setRange(0, len(recipients))
        self.progress.setValue(0)
        self.cancel_button.setVisible(True)
        self.worker = SendWorker(
            self.email_service,
            recipients,
            self.subject.text(),
            self.body.toPlainText(),
            "html",
            attachment_paths,
            template_id,
            template_version_id,
            self.database,
            delay,
            self.template_service,
            self.job_role.text(),
            self.settings.get("sender_name", ""),
            recipient_job_roles,
        )
        self.worker.progress.connect(self.update_progress)
        self.worker.finished_batch.connect(self.finish_send)
        self.worker.start()
        self.logger.log("INFO", "EMAIL_SEND_INITIATED", f"Started batch for {len(recipients)} recipients", self.database)

    def update_progress(self, current: int, total: int, submitted: int, failed: int, recipient: str) -> None:
        self.progress.setValue(current)
        self.status.setText(
            f"Processing {recipient} | Submitted: {submitted} | Failed: {failed} | {current}/{total}"
        )

    def cancel_send(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.status.setText("Cancellation requested. Submitted emails remain submitted.")

    def finish_send(self) -> None:
        self.cancel_button.setVisible(False)
        self.status.setText("Batch complete.")
