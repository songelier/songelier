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

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from songelier.errors import NotFound, Refused
from songelier.mail import Mailer
from songelier.people.limits import limit_mail_requests
from songelier.people.members import find_member, has_joined
from songelier.people.passwords import hash_password
from songelier.people.sessions import log_out_everywhere
from songelier.people.tokens import hash_token
from songelier.people.visitors import Visitor
from songelier.storage.models import FailedLogin, Member, PasswordLink, utcnow

PAGE = "/set-password"
INVITE_LASTS = timedelta(days=7)
RESET_LASTS = timedelta(days=1)

# The same for a link that was used, replaced, has expired or never existed.
NO_LONGER_WORKS = "This link no longer works. Ask an Admin for a new one."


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


def request_link(db: Session, visitor: Visitor, mailer: Mailer, username: str) -> None:
    """Mail a reset link to a Member who forgot their password, if they have a
    confirmed address. Nothing here tells: all that depends on the username
    happens afterwards."""
    if not mailer.on:
        raise Refused("Ask an Admin for a link to choose a password.")
    limit_mail_requests(db, visitor, "reset", username)
    engine = db.get_bind()

    def mail_it() -> None:
        with Session(engine) as later:
            member = find_member(later, username)
            if member is not None and member.email_confirmed:
                mail_link(later, mailer, member, make_link(later, member))

    mailer.later(mail_it)


def _works(token: str) -> tuple:
    """The conditions for this token's link, as long as it works."""
    return (
        PasswordLink.token_hash == hash_token(token),
        PasswordLink.expires_at > utcnow(),
    )


def whose_link(db: Session, token: str) -> Member:
    """Whose link it is, or NotFound."""
    member = db.scalar(select(Member).join(PasswordLink).where(*_works(token)))
    if member is None:
        raise NotFound(NO_LONGER_WORKS)
    return member


def use_link(db: Session, token: str, password: str) -> Member:
    """Choose a password with a link, which uses it up. The Member's other
    devices and their phone apps are logged out. Not committed."""
    member = whose_link(db, token)
    password_hash = hash_password(password, member.username)
    # Of two uses at the same moment, only one finds the link to delete.
    used = db.execute(
        delete(PasswordLink).where(*_works(token)).returning(PasswordLink.mailed_to)
    ).one_or_none()
    if used is None:
        raise NotFound(NO_LONGER_WORKS)
    if used.mailed_to is not None and used.mailed_to == member.email:
        member.email_confirmed = True
    log_out_everywhere(db, member)
    db.execute(
        delete(FailedLogin).where(FailedLogin.username == member.username.lower())
    )
    member.password_hash = password_hash
    return member
