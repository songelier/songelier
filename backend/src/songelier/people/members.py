"""Members: creating them, their passwords and their personal settings."""

import json
import re
from enum import StrEnum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from songelier.errors import Refused
from songelier.people.passwords import hash_password, verify
from songelier.storage.models import Member

MAX_EMAIL_LENGTH = 254
# Only a mail to it can tell whether an address is right.
# Without characters that could make it more than one address in a mail.
EMAIL_PATTERN = re.compile(r"[^@\s,;:<>()\[\]\\\"]+@[^@\s,;:<>()\[\]\\\"]+")
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,40}")


class MemberColor(StrEnum):
    """The Member's colour, which tints the app (see docs/design.md)."""

    COBALT = "cobalt"
    TEAL = "teal"
    PLUM = "plum"
    AMBER = "amber"
    ROSE = "rose"
    FOREST = "forest"


class Theme(StrEnum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class MemberError(Refused):
    """A request about Members that can't be carried out; the message says why."""


def password_matches(member: Member | None, password: str) -> bool:
    """Check a password, taking the same time whether or not the Member exists
    and has chosen one."""
    return verify(member.password_hash if member else None, password)


def check_own_password(member: Member, password: str) -> None:
    """Refuse a Member who changes something important and doesn't give their
    current password."""
    if not password_matches(member, password):
        raise Refused("Current password is wrong.")


def has_joined(member: Member) -> bool:
    """Whether the Member has ever had a way in, rather than only an invite."""
    return member.password_hash is not None or member.last_seen_at is not None


def clean_email(email: str | None) -> str | None:
    """The address as it is stored; None when left empty."""
    email = (email or "").strip()
    if not email:
        return None
    if (
        len(email) > MAX_EMAIL_LENGTH
        or not email.isprintable()
        or not EMAIL_PATTERN.fullmatch(email)
    ):
        raise MemberError("That isn't an email address.")
    return email


def find_member(db: Session, username: str) -> Member | None:
    """Look a Member up by username, ignoring case."""
    return db.scalar(select(Member).where(Member.username == username.strip()))


def is_called(member: Member, username: str) -> bool:
    """Whether this is the Member's username, by find_member's rules."""
    return member.username.lower() == username.strip().lower()


def create_member(
    db: Session,
    username: str,
    password: str | None = None,
    *,
    admin: bool = False,
    color: MemberColor | None = None,
    email: str | None = None,
) -> Member:
    """Create a Member. The first Member is always an Admin. Without a
    password, they need a link to choose one (password_links.py).

    Without a colour, the Member gets the first colour nobody has yet (or the
    least used one once all are taken).
    """
    username = username.strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise MemberError(
            "Usernames are 1 to 40 letters, digits, dots, dashes or underscores."
        )
    if find_member(db, username):
        raise MemberError(f"A Member called {username} already exists.")
    is_first = db.scalar(select(func.count()).select_from(Member)) == 0
    member = Member(
        username=username,
        password_hash=None if password is None else hash_password(password, username),
        email=clean_email(email),
        admin=admin or is_first,
        color=color or _least_used_color(db),
        theme=Theme.SYSTEM,
    )
    db.add(member)
    db.flush()
    return member


def _least_used_color(db: Session) -> MemberColor:
    used = dict(
        db.execute(select(Member.color, func.count()).group_by(Member.color)).all()
    )
    return min(MemberColor, key=lambda color: used.get(color, 0))


# Preferences.

# Room for every list's columns and sort order, and more, but not for abuse.
MAX_PREFERENCES_BYTES = 16 * 1024


def save_preferences(member: Member, changes: dict[str, Any]) -> None:
    """Save some of the Member's preferences: each top-level key given replaces
    the one saved, and None removes it."""
    merged = {**member.preferences, **changes}
    merged = {key: value for key, value in merged.items() if value is not None}
    if len(json.dumps(merged)) > MAX_PREFERENCES_BYTES:
        raise Refused("Preferences are too big.")
    member.preferences = merged


# How a Member's song lists look: columns, sort orders, the view the app
# opens on and that of the Inbox. "Reset views" forgets them, and leaves any other
# preference.
VIEW_PREFERENCES = ("columns", "sort", "view", "inbox_view")


def reset_views(member: Member) -> None:
    """Forget how the Member's song lists look, back to the defaults."""
    member.preferences = {
        key: value
        for key, value in member.preferences.items()
        if key not in VIEW_PREFERENCES
    }
