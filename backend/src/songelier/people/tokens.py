"""Secrets that the app hands out, such as a session's token. Only their
hashes are stored, so that the database or a backup of it is no way in."""

import hashlib


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
