import re


class RecipientService:
    EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def parse(self, text: str) -> tuple[list[str], list[str], list[str]]:
        candidates = [part for part in re.split(r"[,\n;]+", text) if part.strip()]
        unique: list[str] = []
        duplicates: list[str] = []
        invalid: list[str] = []
        seen = set()
        for candidate in candidates:
            email = candidate.strip()
            normalized = email.lower()
            if normalized in seen:
                duplicates.append(email)
                continue
            seen.add(normalized)
            if self.EMAIL_PATTERN.fullmatch(email):
                unique.append(email)
            else:
                invalid.append(email)
        return unique, duplicates, invalid
