from app.core.database import Database
from app.models.template_model import Template


class TemplateRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def list_templates(self) -> list[Template]:
        rows = self.database.query(
            """
            SELECT t.id, t.template_name, t.description, t.is_default,
                   v.id AS version_id, v.subject, v.body, v.body_format, v.version_number
            FROM email_templates t
            LEFT JOIN email_template_versions v ON v.id = t.current_version_id
            WHERE t.is_active = 1
            ORDER BY t.updated_at DESC
            """
        )
        return [
            Template(row["id"], row["template_name"], row["description"] or "", row["subject"] or "",
                     row["body"] or "", row["body_format"] or "html", row["version_number"] or 1,
                     bool(row["is_default"]))
            for row in rows
        ]

    def get(self, template_id: int) -> Template | None:
        row = self.database.query_one(
            """
            SELECT t.id, t.template_name, t.description, t.is_default,
                   v.subject, v.body, v.body_format, v.version_number
            FROM email_templates t
            JOIN email_template_versions v ON v.id = t.current_version_id
            WHERE t.id = ?
            """,
            (template_id,),
        )
        if not row:
            return None
        return Template(row["id"], row["template_name"], row["description"] or "", row["subject"],
                        row["body"], row["body_format"], row["version_number"], bool(row["is_default"]))

    def get_default(self) -> Template | None:
        row = self.database.query_one(
            "SELECT id FROM email_templates WHERE is_default = 1 AND is_active = 1 LIMIT 1"
        )
        return self.get(row["id"]) if row else None

    def create(self, name: str, description: str, subject: str, body: str, body_format: str = "html") -> int:
        cursor = self.database.execute(
            "INSERT INTO email_templates(template_name, description) VALUES (?, ?)",
            (name, description),
        )
        template_id = cursor.lastrowid
        version = self.database.execute(
            """
            INSERT INTO email_template_versions(template_id, version_number, subject, body, body_format, change_description)
            VALUES (?, 1, ?, ?, ?, 'Initial version')
            """,
            (template_id, subject, body, body_format),
        )
        self.database.execute(
            "UPDATE email_templates SET current_version_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (version.lastrowid, template_id),
        )
        return template_id

    def update(self, template_id: int, name: str, description: str, subject: str, body: str, body_format: str = "html") -> None:
        current = self.database.query_one(
            "SELECT v.version_number FROM email_template_versions v "
            "JOIN email_templates t ON t.current_version_id = v.id WHERE t.id = ?",
            (template_id,),
        )
        next_version = (current["version_number"] if current else 0) + 1
        version = self.database.execute(
            """
            INSERT INTO email_template_versions(template_id, version_number, subject, body, body_format, change_description)
            VALUES (?, ?, ?, ?, ?, 'Updated version')
            """,
            (template_id, next_version, subject, body, body_format),
        )
        self.database.execute(
            "UPDATE email_templates SET template_name = ?, description = ?, current_version_id = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (name, description, version.lastrowid, template_id),
        )

    def set_default(self, template_id: int) -> None:
        self.database.execute("UPDATE email_templates SET is_default = 0")
        self.database.execute("UPDATE email_templates SET is_default = 1 WHERE id = ?", (template_id,))

    def delete(self, template_id: int) -> None:
        self.database.execute("UPDATE email_templates SET is_active = 0 WHERE id = ?", (template_id,))

    def versions(self, template_id: int) -> list:
        return self.database.query(
            "SELECT * FROM email_template_versions WHERE template_id = ? ORDER BY version_number DESC",
            (template_id,),
        )

    def restore_version(self, template_id: int, version_id: int) -> None:
        old = self.database.query_one(
            "SELECT subject, body, body_format FROM email_template_versions WHERE id = ? AND template_id = ?",
            (version_id, template_id),
        )
        if not old:
            raise ValueError("Template version not found.")
        current = self.database.query_one(
            "SELECT t.template_name, t.description, v.version_number FROM email_templates t "
            "JOIN email_template_versions v ON v.id = t.current_version_id WHERE t.id = ?",
            (template_id,),
        )
        self.update(template_id, current["template_name"], current["description"], old["subject"], old["body"], old["body_format"])
