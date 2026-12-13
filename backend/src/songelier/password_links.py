"""Invite links and reset links: one-time links with which a Member chooses
their own password, so that no Admin ever knows it.

An Admin makes a link and passes it on. An invite link is for a new Member, a
reset link for one who has used the app before. Opening a link changes nothing,
as messaging apps open links to show a preview: choosing a password uses it up.

The token is in the part of the address after the "#", which browsers keep to
themselves, so it can't end up in a log. The page sends it in the body of a
request. Only its hash is stored, as for sessions.

With a mail server in the settings (ADR-0009), an Admin can have the link
mailed, and a Member who forgot their password can ask for one. A reset link
is only mailed to an address its Member has confirmed.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from songelier.auth import (
    MemberOut,
    log_out_everywhere,
    start_session,
)
from songelier.deps import Db, MailerDep
from songelier.limits import limit_mail_requests
from songelier.mail import Mailer
from songelier.members import find_member, has_joined
from songelier.models import FailedLogin, Member, PasswordLink, utcnow
from songelier.passwords import PasswordError, hash_password
from songelier.tokens import hash_token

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

    @property
    def token(self) -> str:
        return self.path.partition("#")[2]


def make_link(db: Session, member: Member) -> NewLink:
    """Make the Member's link, in place of any they had."""
    token = secrets.token_urlsafe(32)
    expires_at = utcnow() + (RESET_LASTS if has_joined(member) else INVITE_LASTS)
    db.merge(
        PasswordLink(
            member_id=member.id,
            token_hash=hash_token(token),
            expires_at=expires_at,
            mailed_to=None,
        )
    )
    return NewLink(path=f"{PAGE}#{token}", expires_at=expires_at)


def can_mail(member: Member) -> bool:
    """Whether the Member's link may be mailed: an invite to any address, as
    the account is still empty, but a reset only to a confirmed one."""
    return member.email is not None and (
        member.email_confirmed or not has_joined(member)
    )


def mail_link(db: Session, mailer: Mailer, member: Member, link: NewLink) -> str:
    """Commit, and mail the Member their new link. Gives the address it went
    to, or raises MailError."""
    assert member.email is not None and can_mail(member)
    email = member.email
    subject, text = _mail(member, mailer.address + link.path)
    db.commit()  # a slow mail server mustn't keep others from writing
    mailer.send(email, subject, text)
    db.execute(
        update(PasswordLink)
        .where(PasswordLink.token_hash == hash_token(link.token))
        .values(mailed_to=email)
    )
    db.commit()
    return email


def _mail(member: Member, address: str) -> tuple[str, str]:
    """The subject and text of the mail with a link."""
    if has_joined(member):
        return "Choose a new password for Songelier", (
            f"Hello {member.username},\n\n"
            "Open this link to choose a new password for Songelier:\n\n"
            f"{address}\n\n"
            "It works once, for 1 day. If you get several of these mails, only"
            " the newest link works.\n\n"
            "If you didn't ask for it, you can ignore this mail: your password"
            " stays as it is. Don't pass the link on, as it opens your"
            " account.\n"
        )
    return "Your invitation to Songelier", (
        f"Hello {member.username},\n\n"
        "You are invited to Songelier, to listen to music. Open this link to"
        " choose your password:\n\n"
        f"{address}\n\n"
        "It works once, for 7 days. After that, or if you get several of these"
        " mails, only the newest link works.\n\n"
        "If you don't know what this is about, you can ignore this mail.\n"
    )


class ForgottenPassword(BaseModel):
    username: str = Field(max_length=200)


@router.post("/request", status_code=status.HTTP_202_ACCEPTED)
def request_link(
    body: ForgottenPassword, request: Request, db: Db, mailer: MailerDep
) -> None:
    """Mail a reset link to a Member who forgot their password, if they have a
    confirmed address. The answer doesn't tell: all that depends on the
    username happens afterwards."""
    if not mailer.on:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Ask an Admin for a link to choose a password."
        )
    limit_mail_requests(db, request, "reset", body.username)
    engine = request.app.state.engine

    def mail_it() -> None:
        with Session(engine) as later:
            member = find_member(later, body.username)
            if member is not None and member.email_confirmed:
                mail_link(later, mailer, member, make_link(later, member))

    mailer.later(mail_it)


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
        password_hash = hash_password(body.password, member.username)
    except PasswordError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from None
    # Of two uses at the same moment, only one finds the link to delete.
    used = db.execute(
        delete(PasswordLink)
        .where(*_works(body.token))
        .returning(PasswordLink.mailed_to)
    ).one_or_none()
    if used is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_LONGER_WORKS)
    if used.mailed_to is not None and used.mailed_to == member.email:
        member.email_confirmed = True
    log_out_everywhere(db, member)
    db.execute(
        delete(FailedLogin).where(FailedLogin.username == member.username.lower())
    )
    member.password_hash = password_hash
    start_session(db, request, response, member)
    return MemberOut.model_validate(member, from_attributes=True)
