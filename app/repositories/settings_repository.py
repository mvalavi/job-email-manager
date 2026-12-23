from app.core.database import Database


class SettingsRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get(self, key: str, default: str = "") -> str:
        row = self.database.query_one("SELECT setting_value FROM settings WHERE setting_key = ?", (key,))
        return row["setting_value"] if row and row["setting_value"] is not None else default

    def set(self, key: str, value: str) -> None:
        self.database.execute(
            "INSERT INTO settings(setting_key, setting_value) VALUES (?, ?) "
            "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value, updated_at = CURRENT_TIMESTAMP",
            (key, value),
        )
