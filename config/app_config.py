import os
import json
from pathlib import Path


class AppConfig:
    def __init__(self) -> None:
        local_app_data = os.environ.get("LOCALAPPDATA")
        self.default_data_dir = (
            Path(local_app_data) / "JobEmailManager"
            if local_app_data
            else Path.home() / ".job_email_manager"
        )
        self.location_config_path = (
            Path(local_app_data) / "JobEmailManager-location.json"
            if local_app_data
            else Path.home() / ".job_email_manager-location.json"
        )
        self.data_dir = self._load_data_dir()
        self._update_paths()

    def _load_data_dir(self) -> Path:
        if self.location_config_path.exists():
            try:
                configured = json.loads(self.location_config_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise RuntimeError(f"Could not read the app storage configuration: {error}") from error
            if not isinstance(configured, dict) or not configured.get("data_dir"):
                raise RuntimeError("The app storage configuration does not contain a valid data directory.")
            return Path(configured["data_dir"]).expanduser().resolve()
        return self.default_data_dir.resolve()

    def _update_paths(self) -> None:
        base = self.data_dir
        self.database_dir = base / "database"
        self.attachments_dir = base / "attachments"
        self.logs_dir = base / "logs"
        self.vault_dir = base / "vault"
        self.database_path = self.database_dir / "job_email_manager.sqlite3"
        self.vault_path = self.vault_dir / "vault.bin"
        self.verifier_path = self.vault_dir / "password.json"
        self.log_path = self.logs_dir / "application.log"
        for directory in (
            self.data_dir,
            self.database_dir,
            self.attachments_dir,
            self.logs_dir,
            self.vault_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def set_data_dir(self, data_dir: Path) -> None:
        self.data_dir = data_dir.expanduser().resolve()
        self._update_paths()
        self.location_config_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.location_config_path.with_suffix(".tmp")
        temp_path.write_text(
            json.dumps({"data_dir": str(self.data_dir)}, indent=2),
            encoding="utf-8",
        )
        temp_path.replace(self.location_config_path)
