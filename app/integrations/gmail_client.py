import base64
import json
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.constants import GMAIL_SEND_SCOPE


class GmailClient:
    def __init__(self, security) -> None:
        self.security = security

    def connect(self, client_secret_file: str) -> dict:
        flow = InstalledAppFlow.from_client_secrets_file(
            client_secret_file,
            scopes=[GMAIL_SEND_SCOPE],
        )
        credentials = flow.run_local_server(port=0, timeout_seconds=120)
        vault = self.security.load_vault()
        vault["gmail_credentials"] = {
            "token": credentials.token,
            "refresh_token": credentials.refresh_token,
            "token_uri": credentials.token_uri,
            "client_id": credentials.client_id,
            "client_secret": credentials.client_secret,
            "scopes": credentials.scopes,
        }
        self.security.save_vault(vault)
        return {"connected": True}

    def disconnect(self) -> None:
        vault = self.security.load_vault()
        vault.pop("gmail_credentials", None)
        self.security.save_vault(vault)

    def status(self) -> str:
        vault = self.security.load_vault()
        return "Connected" if vault.get("gmail_credentials") else "Not connected"

    def _credentials(self) -> Optional[Credentials]:
        vault = self.security.load_vault()
        data = vault.get("gmail_credentials")
        if not data:
            return None
        credentials = Credentials(
            token=data.get("token"),
            refresh_token=data.get("refresh_token"),
            token_uri=data.get("token_uri"),
            client_id=data.get("client_id"),
            client_secret=data.get("client_secret"),
            scopes=data.get("scopes") or [GMAIL_SEND_SCOPE],
        )
        if credentials.expired or not credentials.valid:
            credentials.refresh(Request())
            data.update(
                token=credentials.token,
                refresh_token=credentials.refresh_token or data.get("refresh_token"),
            )
            vault["gmail_credentials"] = data
            self.security.save_vault(vault)
        return credentials

    def test_connection(self) -> str:
        credentials = self._credentials()
        if not credentials or not credentials.valid:
            raise RuntimeError("Gmail send authorization is not available.")
        return "Gmail send authorization is valid."

    def send_email(self, recipient: str, subject: str, body: str, body_format: str,
                   attachments: list[str]) -> str:
        credentials = self._credentials()
        if not credentials:
            raise RuntimeError("Gmail is not connected.")
        message = EmailMessage()
        message["To"] = recipient
        message["Subject"] = subject
        if body_format == "html":
            message.set_content("Please view this email in an HTML-capable mail client.")
            message.add_alternative(body, subtype="html")
        else:
            message.set_content(body)
        for attachment in attachments:
            path = Path(attachment)
            if not path.exists():
                raise FileNotFoundError(f"Attachment missing: {path.name}")
            data = path.read_bytes()
            maintype = "application"
            subtype = path.suffix.lstrip(".").lower() or "octet-stream"
            if subtype in {"png", "jpg", "jpeg"}:
                maintype = "image"
                subtype = "jpeg" if subtype == "jpg" else subtype
            elif subtype == "pdf":
                subtype = "pdf"
            elif subtype in {"txt"}:
                maintype = "text"
            message.add_attachment(data, maintype=maintype, subtype=subtype, filename=path.name)
        encoded = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        service = build("gmail", "v1", credentials=credentials)
        try:
            result = service.users().messages().send(
                userId="me",
                body={"raw": encoded},
            ).execute()
            return result.get("id", "")
        except HttpError as error:
            raise RuntimeError(f"Gmail API error: {error.resp.status}") from error
