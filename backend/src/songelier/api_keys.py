"""API keys: how phone apps log in over OpenSubsonic (ADR-0007).

A Member makes a named key in Settings and pastes it into a phone app, as the
password. The key is shown once, but stored as it is: most apps send a token
made from the password, and checking one needs the key. Keys don't expire: they
are revoked by the Member, or with the Member.
"""

import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member
from songelier.deps import Db
from songelier.members import find_member
from songelier.models import ApiKey, Member, utcnow

router = APIRouter(prefix="/api/me/api-keys", dependencies=[Depends(current_member)])

# How often a key's "last used" time is written, at most.
USED_EVERY = timedelta(minutes=5)


class NewApiKey(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class ApiKeyOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    last_used_at: datetime | None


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


def member_for_key(db: Session, key: str) -> Member | None:
    """The Member an API key belongs to; None for an unknown or revoked key."""
    api_key = db.scalar(select(ApiKey).where(ApiKey.key == key))
    return None if api_key is None else _used(db, api_key)


def member_for_login(
    db: Session, username: str, matches: Callable[[str], bool]
) -> Member | None:
    """The Member logging in with their username and one of their API keys as
    the password; `matches` tells whether a key is the one the app sent. None
    for anything else, the Member's own password included."""
    member = find_member(db, username.strip().lower())
    if member is None:
        return None
    keys = db.scalars(select(ApiKey).where(ApiKey.member_id == member.id))
    api_key = next((k for k in keys if matches(k.key)), None)
    return None if api_key is None else _used(db, api_key)


def _out(api_key: ApiKey) -> ApiKeyOut:
    return ApiKeyOut(
        id=api_key.id,
        name=api_key.name,
        created_at=api_key.created_at,
        last_used_at=api_key.last_used_at,
    )


@router.get("")
def list_keys(member: CurrentMember, db: Db) -> list[ApiKeyOut]:
    """The Member's own keys, newest first."""
    keys = db.scalars(
        select(ApiKey)
        .where(ApiKey.member_id == member.id)
        .order_by(ApiKey.created_at.desc(), ApiKey.id.desc())
    )
    return [_out(k) for k in keys]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_key(body: NewApiKey, member: CurrentMember, db: Db) -> CreatedApiKey:
    """Make a key for a phone app. The answer holds the key, the only time it
    is ever shown."""
    name = body.name.strip()
    if not name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Name the key.")
    key = secrets.token_urlsafe(32)
    api_key = ApiKey(member_id=member.id, name=name, key=key)
    db.add(api_key)
    db.commit()
    return CreatedApiKey(**_out(api_key).model_dump(), key=key)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(key_id: int, member: CurrentMember, db: Db) -> Response:
    """Revoke one of the Member's own keys. It stops working at once."""
    api_key = db.get(ApiKey, key_id)
    if api_key is None or api_key.member_id != member.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such API key.")
    db.delete(api_key)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
