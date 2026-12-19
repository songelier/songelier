"""API keys: how phone apps log in over OpenSubsonic (ADR-0007).

A Member makes a named key in Settings and pastes it into a phone app, as the
password. The key is shown once, and stored encrypted (vault.py): most apps send
a token made from the password, and checking one needs the key. Without a secret
key in the settings, phone apps are off. Keys don't expire: they are revoked by
the Member, or with the Member, and stop working with another secret key.
"""

import hmac
import logging
import secrets
from collections.abc import Callable, Iterable
from datetime import timedelta

from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from songelier.errors import NotFound, Refused
from songelier.people.members import find_member
from songelier.people.vault import Vault
from songelier.storage.models import ApiKey, Member, utcnow

logger = logging.getLogger(__name__)

# How often a key's "last used" time is written, at most.
USED_EVERY = timedelta(minutes=5)

PHONE_APPS_OFF = "Phone apps are turned off on this Songelier."


def encrypt_readable_keys(engine: Engine, vault: Vault) -> None:
    """At the start: encrypt the API keys from before they were, and say in the
    log when there are keys that can't work."""
    with Session(engine) as db:
        keys = db.scalars(select(ApiKey)).all()
        readable = [k for k in keys if k.readable_key is not None]
        if vault.on and readable:
            for api_key in readable:
                assert api_key.readable_key is not None
                api_key.encrypted_key = vault.encrypt(api_key.readable_key)
                api_key.readable_key = None
            db.commit()
        broken = sum(vault.decrypt(k.encrypted_key) is None for k in keys)
    if vault.on and readable:
        # Changed and deleted rows stay in the file until it is written anew.
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as raw:
            raw.execute(text("VACUUM"))
            raw.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
        logger.warning(
            "Encrypted the API keys: %s. Backups from before this still hold them"
            " readable.",
            len(readable),
        )
    if broken:
        why = "made with another one" if vault.on else "it isn't set"
        logger.warning(
            "API keys that don't work with this SONGELIER_SECRET_KEY (%s): %s",
            why,
            broken,
        )


def _used(db: Session, api_key: ApiKey) -> Member:
    """Note that the key was used, and give its Member."""
    now = utcnow()
    if api_key.last_used_at is None or now - api_key.last_used_at >= USED_EVERY:
        api_key.last_used_at = now
        db.commit()
    return api_key.member


def _matching(
    vault: Vault, api_keys: Iterable[ApiKey], matches: Callable[[str], bool]
) -> ApiKey | None:
    """The first of these keys that matches once decrypted."""
    for api_key in api_keys:
        key = vault.decrypt(api_key.encrypted_key)
        if key is not None and matches(key):
            return api_key
    return None


def member_for_key(db: Session, vault: Vault, key: str) -> Member | None:
    """The Member an API key belongs to; None for an unknown or revoked key.
    A household has few enough keys to look through them all."""
    sent = key.encode()
    api_key = _matching(
        vault,
        db.scalars(select(ApiKey)),
        lambda stored: hmac.compare_digest(stored.encode(), sent),
    )
    return None if api_key is None else _used(db, api_key)


def member_for_login(
    db: Session, vault: Vault, username: str, matches: Callable[[str], bool]
) -> Member | None:
    """The Member logging in with their username and one of their API keys as
    the password; `matches` tells whether a key is the one the app sent. None
    for anything else, the Member's own password included."""
    member = find_member(db, username.strip().lower())
    if member is None:
        return None
    keys = db.scalars(select(ApiKey).where(ApiKey.member_id == member.id))
    api_key = _matching(vault, keys, matches)
    return None if api_key is None else _used(db, api_key)


def keys_of(db: Session, member: Member) -> list[ApiKey]:
    """The Member's keys, newest first."""
    return list(
        db.scalars(
            select(ApiKey)
            .where(ApiKey.member_id == member.id)
            .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
        )
    )


def too_many_keys(count: int, most: int) -> str:
    """Why a Member with this many keys can't make another."""
    keys = "1 key" if count == 1 else f"{count} keys"
    allowed = "the most allowed" if count == most else f"and {most} is the most allowed"
    return (
        f"You have {keys}, {allowed}."
        " Revoke one you no longer use before making another."
    )


def new_key(
    db: Session, vault: Vault, member: Member, name: str, most: int
) -> tuple[ApiKey, str]:
    """Make a key for a phone app, and commit. Gives the key itself too, the
    only time it can be shown. A Member with `most` keys or more gets none."""
    if not vault.on:
        raise Refused(PHONE_APPS_OFF)
    count = db.scalar(
        select(func.count()).select_from(ApiKey).where(ApiKey.member_id == member.id)
    )
    if count is not None and count >= most:
        raise Refused(too_many_keys(count, most))
    key = secrets.token_urlsafe(32)
    api_key = ApiKey(member_id=member.id, name=name, encrypted_key=vault.encrypt(key))
    db.add(api_key)
    db.commit()
    return api_key, key


def revoke_key(db: Session, member: Member, key_id: int) -> None:
    """Revoke one of the Member's own keys, and commit. It stops working at
    once."""
    api_key = db.get(ApiKey, key_id)
    if api_key is None or api_key.member_id != member.id:
        raise NotFound("No such API key.")
    db.delete(api_key)
    db.commit()
