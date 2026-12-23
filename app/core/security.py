import json
import os
import secrets
from pathlib import Path
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class SecurityManager:
    def __init__(self, config) -> None:
        self.config = config
        self.hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
        self._key: Optional[bytearray] = None

    def is_initialized(self) -> bool:
        return self.config.verifier_path.exists()

    def create_master_password(self, password: str) -> None:
        if len(password) < 3:
            raise ValueError("Master password must be at least 3 characters.")
        salt = secrets.token_bytes(32)
        password_hash = self.hasher.hash(password + salt.hex())
        verifier = {"salt": salt.hex(), "password_hash": password_hash}
        self.config.verifier_path.write_text(json.dumps(verifier), encoding="utf-8")
        self._derive_key(password, salt)
        self.save_vault({})

    def unlock(self, password: str) -> bool:
        if not self.is_initialized():
            return False
        try:
            verifier = json.loads(self.config.verifier_path.read_text(encoding="utf-8"))
            salt = bytes.fromhex(verifier["salt"])
            self.hasher.verify(verifier["password_hash"], password + salt.hex())
            self._derive_key(password, salt)
            return True
        except (VerifyMismatchError, KeyError, ValueError, json.JSONDecodeError):
            self._key = None
            return False

    def lock(self) -> None:
        if self._key:
            self._key[:] = b"\0" * len(self._key)
        self._key = None

    def _derive_key(self, password: str, salt: bytes) -> None:
        from argon2.low_level import hash_secret_raw, Type

        self._key = bytearray(
            hash_secret_raw(
                secret=password.encode("utf-8"),
                salt=salt,
                time_cost=3,
                memory_cost=65536,
                parallelism=2,
                hash_len=32,
                type=Type.ID,
            )
        )

    def encrypt(self, plaintext: str) -> str:
        if not self._key:
            raise RuntimeError("The secure vault is locked.")
        nonce = os.urandom(12)
        ciphertext = AESGCM(self._key).encrypt(nonce, plaintext.encode("utf-8"), None)
        return (nonce + ciphertext).hex()

    def decrypt(self, ciphertext_hex: str) -> str:
        if not self._key:
            raise RuntimeError("The secure vault is locked.")
        raw = bytes.fromhex(ciphertext_hex)
        plaintext = AESGCM(self._key).decrypt(raw[:12], raw[12:], None)
        return plaintext.decode("utf-8")

    def save_vault(self, data: dict) -> None:
        plaintext = json.dumps(data, ensure_ascii=False)
        self.config.vault_path.write_text(self.encrypt(plaintext), encoding="utf-8")

    def load_vault(self) -> dict:
        if not self.config.vault_path.exists():
            return {}
        ciphertext = self.config.vault_path.read_text(encoding="utf-8")
        if not ciphertext:
            return {}
        return json.loads(self.decrypt(ciphertext))
