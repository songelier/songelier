"""What a new password must be like, and keeping passwords as hashes.

Length counts, and not being one that others have chosen too. There are no
rules about capitals, digits or signs: they make a password harder to remember,
not to guess. Everything is checked here, and no password is sent anywhere.
"""

import gzip
import string
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from songelier.errors import Refused

MIN_LENGTH = 10
MAX_LENGTH = 200
# A common word with up to this many digits or signs behind it is still
# common, such as "Summer2026!".
MAX_ENDING = 5
# One to a line, in lower case; made by scripts/make_common_passwords.py.
COMMON_PASSWORDS = Path(__file__).parent / "common_passwords.txt.gz"

_hasher = PasswordHasher()
# Verified against when there is no password, so that it takes as long.
_DUMMY_HASH = _hasher.hash("not a real password")


class PasswordError(Refused):
    """A password that can't be chosen; the message says why."""


def check_password(password: str, username: str) -> None:
    """Refuse a new password that is too short or easily guessed."""
    if len(password) < MIN_LENGTH:
        raise PasswordError(f"Passwords need at least {MIN_LENGTH} characters.")
    if len(password) > MAX_LENGTH:
        raise PasswordError(f"Passwords can have up to {MAX_LENGTH} characters.")
    lowered = password.lower()
    word = lowered.rstrip(string.digits + string.punctuation + " ")
    if word in (username.lower(), "songelier"):
        raise PasswordError("That password is easy to guess. Choose another.")
    short_ending = len(lowered) - len(word) <= MAX_ENDING
    if _is_common(lowered) or (short_ending and _is_common(word)):
        raise PasswordError("Many people use that password. Choose another.")


def _is_common(password: str) -> bool:
    """Read afresh each time: passwords are rarely chosen, and the list would
    take up memory for nothing."""
    listed = gzip.decompress(COMMON_PASSWORDS.read_bytes())
    return "\n" not in password and f"\n{password}\n".encode() in listed


def hash_password(password: str, username: str) -> str:
    """The hash to store of a Member's new password, or PasswordError."""
    check_password(password, username)
    return _hasher.hash(password)


def verify(password_hash: str | None, password: str) -> bool:
    """Check a password, taking the same time when there is none to match."""
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except VerificationError:
        return False
    return password_hash is not None
