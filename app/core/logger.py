import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class AppLogger:
    def __init__(self, log_path: Path) -> None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("JobEmailManager")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False
        if not self.logger.handlers:
            self._add_handler(log_path)

    def _add_handler(self, log_path: Path) -> None:
        handler = RotatingFileHandler(log_path, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self.logger.addHandler(handler)

    def relocate(self, log_path: Path) -> None:
        for handler in list(self.logger.handlers):
            handler.flush()
            handler.close()
            self.logger.removeHandler(handler)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self._add_handler(log_path)

    def log(self, level: str, event_type: str, message: str, database=None) -> None:
        safe_level = getattr(logging, level.upper(), logging.INFO)
        self.logger.log(safe_level, "%s | %s", event_type, message)
        if database is not None:
            database.execute(
                "INSERT INTO application_logs(log_level, event_type, message) VALUES (?, ?, ?)",
                (level.upper(), event_type, message),
            )
