from dataclasses import dataclass
from typing import Optional


@dataclass
class Template:
    id: int
    template_name: str
    description: str
    subject: str
    body: str
    body_format: str
    version_number: int
    is_default: bool
