import sqlite3
from pathlib import Path
from typing import Iterable, Optional


class Database:
    def __init__(self, path: Path) -> None:
        self._connect(path)
        self._migrate()

    def _connect(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = str(path)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")

    def relocate(self, path: Path) -> None:
        self.connection.close()
        self._connect(path)
        self._migrate()

    def close(self) -> None:
        self.connection.close()

    def _migrate(self) -> None:
        self.connection.executescript(
            """
            PRAGMA user_version = 1;
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY,
                setting_key TEXT UNIQUE NOT NULL,
                setting_value TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS email_templates (
                id INTEGER PRIMARY KEY,
                template_name TEXT NOT NULL,
                description TEXT DEFAULT '',
                current_version_id INTEGER,
                is_default INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS email_template_versions (
                id INTEGER PRIMARY KEY,
                template_id INTEGER NOT NULL,
                version_number INTEGER NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                body_format TEXT NOT NULL DEFAULT 'html',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                change_description TEXT DEFAULT '',
                FOREIGN KEY(template_id) REFERENCES email_templates(id) ON DELETE CASCADE,
                UNIQUE(template_id, version_number)
            );
            CREATE TABLE IF NOT EXISTS attachments (
                id INTEGER PRIMARY KEY,
                file_name TEXT NOT NULL,
                original_file_name TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                is_default INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS email_history (
                id INTEGER PRIMARY KEY,
                recipient_email TEXT NOT NULL,
                template_id INTEGER,
                template_version_id INTEGER,
                subject TEXT NOT NULL,
                status TEXT NOT NULL,
                gmail_message_id TEXT,
                error_message TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT
            );
            CREATE TABLE IF NOT EXISTS application_logs (
                id INTEGER PRIMARY KEY,
                log_level TEXT NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        self.connection.commit()

    def execute(self, sql: str, parameters: tuple = ()) -> sqlite3.Cursor:
        cursor = self.connection.execute(sql, parameters)
        self.connection.commit()
        return cursor

    def query(self, sql: str, parameters: tuple = ()) -> list[sqlite3.Row]:
        return self.connection.execute(sql, parameters).fetchall()

    def query_one(self, sql: str, parameters: tuple = ()) -> Optional[sqlite3.Row]:
        return self.connection.execute(sql, parameters).fetchone()
