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
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member
from songelier.deps import Db
from songelier.members import find_member
from songelier.models import ApiKey, Member, utcnow
from songelier.vault import Vault, VaultDep

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/me/api-keys", dependencies=[Depends(current_member)])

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


class NewApiKey(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class ApiKeyOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    last_used_at: datetime | None
    works: bool  # not without the secret key it was made with


class CreatedApiKey(ApiKeyOut):
    # The key itself, shown this once.
    key: str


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


def _out(vault: Vault, api_key: ApiKey) -> ApiKeyOut:
    return ApiKeyOut(
        id=api_key.id,
        name=api_key.name,
        created_at=api_key.created_at,
        last_used_at=api_key.last_used_at,
        works=vault.decrypt(api_key.encrypted_key) is not None,
    )


@router.get("")
def list_keys(member: CurrentMember, db: Db, vault: VaultDep) -> list[ApiKeyOut]:
    """The Member's own keys, newest first."""
    keys = db.scalars(
        select(ApiKey)
        .where(ApiKey.member_id == member.id)
        .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
    )
    return [_out(vault, k) for k in keys]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_key(
    body: NewApiKey, member: CurrentMember, db: Db, vault: VaultDep
) -> CreatedApiKey:
    """Make a key for a phone app. The answer holds the key, the only time it
    is ever shown."""
    if not vault.on:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, PHONE_APPS_OFF)
    name = body.name.strip()
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Name the key.")
    key = secrets.token_urlsafe(32)
    api_key = ApiKey(member_id=member.id, name=name, encrypted_key=vault.encrypt(key))
    db.add(api_key)
    db.commit()
    return CreatedApiKey(**_out(vault, api_key).model_dump(), key=key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(key_id: int, member: CurrentMember, db: Db) -> Response:
    """Revoke one of the Member's own keys. It stops working at once."""
    api_key = db.get(ApiKey, key_id)
    if api_key is None or api_key.member_id != member.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such API key.")
    db.delete(api_key)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
