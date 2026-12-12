"""Encrypting what the app has to read again, so that the database or a backup
of it isn't enough to use it: the API keys (ADR-0007).

The secret it takes is in the server's settings, and never in the database.
"""

import base64
from typing import Annotated

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi import Depends, Request

from songelier.settings import Settings


class Vault:
    """Without a secret key in the settings it is off, and holds nothing."""

    def __init__(self, settings: Settings) -> None:
        self._fernet = None
        if settings.secret_key:
            # A key for this use alone, so that the secret can serve others too.
            derived = HKDF(SHA256(), length=32, salt=None, info=b"songelier api keys")
            key = derived.derive(settings.secret_key.encode())
            self._fernet = Fernet(base64.urlsafe_b64encode(key))

    @property
    def on(self) -> bool:
        return self._fernet is not None

    def encrypt(self, text: str) -> str:
        assert self._fernet is not None
        return self._fernet.encrypt(text.encode()).decode()

    def decrypt(self, encrypted: str | None) -> str | None:
        """The text; None without the secret key it was encrypted with."""
        if self._fernet is None or encrypted is None:
            return None
        try:
            return self._fernet.decrypt(encrypted).decode()
        except InvalidToken:
            return None


def get_vault(request: Request) -> Vault:
    return request.app.state.vault


VaultDep = Annotated[Vault, Depends(get_vault)]
