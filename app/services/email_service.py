from app.integrations.gmail_client import GmailClient


class EmailService:
    def __init__(self, gmail_client: GmailClient) -> None:
        self.gmail = gmail_client

    def send(self, recipient: str, subject: str, body: str, body_format: str, attachments: list[str]) -> str:
        return self.gmail.send_email(recipient, subject, body, body_format, attachments)
