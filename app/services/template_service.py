import re
from datetime import date

from app.repositories.template_repository import TemplateRepository


class TemplateService:
    PLACEHOLDER_PATTERN = re.compile(r"\{\{([a-zA-Z0_9_]+)\}\}")

    def __init__(self, repository: TemplateRepository) -> None:
        self.repository = repository

    def unknown_variables(self, text: str) -> list[str]:
        supported = {"recipient_email", "recipient_name", "company_name", "job_role", "current_date", "sender_name"}
        return sorted(set(self.PLACEHOLDER_PATTERN.findall(text)) - supported)

    def render(self, subject: str, body: str, recipient_email: str,
               recipient_name: str = "", company_name: str = "", job_role: str = "", sender_name: str = "") -> tuple[str, str]:
        values = {
            "recipient_email": recipient_email,
            "recipient_name": recipient_name,
            "company_name": company_name,
            "job_role": job_role,
            "current_date": date.today().isoformat(),
            "sender_name": sender_name,
        }
        rendered_subject = re.sub(
            r"\{\{([a-zA-Z0_9_]+)\}\}",
            lambda match: values.get(match.group(1), match.group(0)),
            subject,
        )
        rendered_body = re.sub(
            r"\{\{([a-zA-Z0_9_]+)\}\}",
            lambda match: values.get(match.group(1), match.group(0)),
            body,
        )
        return rendered_subject, rendered_body
