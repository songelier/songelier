"""Invite links and reset links: one-time links with which a Member chooses
their own password, so that no Admin ever knows it.

An Admin makes a link and passes it on. An invite link is for a new Member, a
reset link for one who has used the app before. Opening a link changes nothing,
as messaging apps open links to show a preview: choosing a password uses it up.

The token is in the part of the address after the "#", which browsers keep to
themselves, so it can't end up in a log. The page sends it in the body of a
request. Only its hash is stored, as for sessions.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from songelier.auth import MemberOut, hash_token, log_out_everywhere, start_session
from songelier.deps import Db
from songelier.members import MemberError, has_joined, hash_password
from songelier.models import FailedLogin, Member, PasswordLink, utcnow

PAGE = "/set-password"
INVITE_LASTS = timedelta(days=7)
RESET_LASTS = timedelta(days=1)

# The same for a link that was used, replaced, has expired or never existed.
NO_LONGER_WORKS = "This link no longer works. Ask an Admin for a new one."

router = APIRouter(prefix="/api/password-links")


@dataclass(frozen=True)
class NewLink:
    """A link just made, the only time it can be shown."""

    path: str  # on this instance
    expires_at: datetime


def make_link(db: Session, member: Member) -> NewLink:
    """Make the Member's link, in place of any they had."""
    token = secrets.token_urlsafe(32)
    expires_at = utcnow() + (RESET_LASTS if has_joined(member) else INVITE_LASTS)
    db.merge(
        PasswordLink(
            member_id=member.id, token_hash=hash_token(token), expires_at=expires_at
        )
    )
    return NewLink(path=f"{PAGE}#{token}", expires_at=expires_at)


class OpenedLink(BaseModel):
    token: str


class UsedLink(OpenedLink):
    password: str


class LinkOut(BaseModel):
    username: str
    invited: bool  # rather than resetting a password


def _works(token: str) -> tuple:
    """The conditions for this token's link, as long as it works."""
    return (
        PasswordLink.token_hash == hash_token(token),
        PasswordLink.expires_at > utcnow(),
    )


def _member(db: Session, token: str) -> Member:
    """Whose link it is, or 404."""
    member = db.scalar(select(Member).join(PasswordLink).where(*_works(token)))
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_LONGER_WORKS)
    return member


@router.post("/open")
def open_link(body: OpenedLink, db: Db) -> LinkOut:
    """Whose link it is. It can still be used after this."""
    member = _member(db, body.token)
    return LinkOut(username=member.username, invited=not has_joined(member))


@router.post("/use")
def use_link(body: UsedLink, request: Request, response: Response, db: Db) -> MemberOut:
    """Choose a password with a link, which uses it up, and log in. The
    Member's other devices and their phone apps are logged out."""
    member = _member(db, body.token)
    try:
        password_hash = hash_password(body.password)
    except MemberError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    # Of two uses at the same moment, only one finds the link to delete.
    used = delete(PasswordLink).where(*_works(body.token))
    if db.scalar(used.returning(PasswordLink.member_id)) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_LONGER_WORKS)
    log_out_everywhere(db, member)
    db.execute(
        delete(FailedLogin).where(FailedLogin.username == member.username.lower())
    )
    member.password_hash = password_hash
    start_session(db, request, response, member)
    return MemberOut.model_validate(member, from_attributes=True)
