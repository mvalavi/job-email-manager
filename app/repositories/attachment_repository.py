from app.core.database import Database
from app.models.attachment_model import Attachment


class AttachmentRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def list(self) -> list[Attachment]:
        rows = self.database.query("SELECT * FROM attachments ORDER BY created_at DESC")
        return [Attachment(row["id"], row["file_name"], row["original_file_name"], row["file_path"],
                           row["file_type"], row["file_size"], bool(row["is_default"])) for row in rows]

    def add(self, file_name: str, original_name: str, file_path: str, file_type: str, file_size: int) -> int:
        cursor = self.database.execute(
            "INSERT INTO attachments(file_name, original_file_name, file_path, file_type, file_size) "
            "VALUES (?, ?, ?, ?, ?)",
            (file_name, original_name, file_path, file_type, file_size),
        )
        return cursor.lastrowid

    def get_default(self) -> Attachment | None:
        row = self.database.query_one("SELECT * FROM attachments WHERE is_default = 1 LIMIT 1")
        if not row:
            return None
        return Attachment(row["id"], row["file_name"], row["original_file_name"], row["file_path"],
                          row["file_type"], row["file_size"], True)

    def set_default(self, attachment_id: int) -> None:
        self.database.execute("UPDATE attachments SET is_default = 0")
        self.database.execute("UPDATE attachments SET is_default = 1 WHERE id = ?", (attachment_id,))

    def delete(self, attachment_id: int) -> None:
        row = self.database.query_one("SELECT file_path FROM attachments WHERE id = ?", (attachment_id,))
        self.database.execute("DELETE FROM attachments WHERE id = ?", (attachment_id,))
        if row:
            try:
                __import__("pathlib").Path(row["file_path"]).unlink(missing_ok=True)
            except OSError:
                pass
