import shutil
from pathlib import Path

from config.constants import SUPPORTED_ATTACHMENT_TYPES
from app.repositories.attachment_repository import AttachmentRepository


class AttachmentService:
    def __init__(self, storage_dir: Path, repository: AttachmentRepository) -> None:
        self.storage_dir = storage_dir
        self.repository = repository

    def import_attachment(self, source: str, max_size_mb: int = 25) -> int:
        source_path = Path(source)
        if not source_path.exists() or not source_path.is_file():
            raise ValueError("The selected file does not exist.")
        suffix = source_path.suffix.lower()
        if suffix not in SUPPORTED_ATTACHMENT_TYPES:
            raise ValueError("Unsupported attachment type.")
        if source_path.stat().st_size > max_size_mb * 1024 * 1024:
            raise ValueError(f"Attachment exceeds the {max_size_mb} MB limit.")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        target = self.storage_dir / source_path.name
        counter = 1
        while target.exists():
            target = self.storage_dir / f"{source_path.stem}_{counter}{source_path.suffix}"
            counter += 1
        shutil.copy2(source_path, target)
        return self.repository.add(
            target.name,
            source_path.name,
            str(target),
            suffix.lstrip("."),
            target.stat().st_size,
        )
