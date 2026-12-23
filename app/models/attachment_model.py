from dataclasses import dataclass


@dataclass
class Attachment:
    id: int
    file_name: str
    original_file_name: str
    file_path: str
    file_type: str
    file_size: int
    is_default: bool
