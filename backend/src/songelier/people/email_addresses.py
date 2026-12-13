"""Members' email addresses, and confirming them.

With a mail server (ADR-0009) every Member needs an address, as their login
codes are mailed there. One they save themselves only counts once they type in
the code mailed to it: a typing mistake would otherwise lock them out, and send
ways into their account to a stranger. One from an Admin is confirmed by the
first mail that proves to reach them.
"""

from sqlalchemy.orm import Session

from songelier.errors import NotFound
from songelier.mail import Mailer
from songelier.people.limits import limit_mail_requests
from songelier.people.mailed_codes import (
    CodeSent,
    TypedCode,
    cancel_codes,
    send_code,
    use_code,
)
from songelier.people.members import MemberError, check_own_password, clean_email
from songelier.people.visitors import Visitor
from songelier.storage.models import Member


def check_email(email: str | None, *, needed: bool) -> str | None:
    """The address as it is stored, or MemberError. It is needed on an
    instance with a mail server."""
    email = clean_email(email)
    if needed and email is None:
        raise MemberError(
            "An email address is needed: the codes for logging in are mailed there."
        )
    return email


def unconfirm(db: Session, member: Member) -> None:
    """Send no reset links to the Member's address until they confirm it."""
    member.email_confirmed = False
    cancel_codes(db, member)


def change_email(db: Session, member: Member, email: str | None) -> None:
    """Change or remove a Member's address; a new one isn't confirmed."""
    if email != member.email:
        member.email = email
        unconfirm(db, member)


def change_own_email(
    db: Session,
    visitor: Visitor,
    mailer: Mailer,
    member: Member,
    password: str,
    email: str | None,
) -> CodeSent | None:
    """Change the Member's email address, and commit. It takes their password,
    as ways into their account are sent there.

    With a mail server a code is mailed to the address instead, and nothing
    changes until they confirm it with that."""
    check_own_password(member, password)
    email = check_email(email, needed=mailer.on)
    if not mailer.on:
        change_email(db, member, email)
        db.commit()
    elif email is not None and not (member.email_confirmed and email == member.email):
        limit_mail_requests(db, visitor, "confirm", member.username)
        return send_code(db, mailer, member, "confirm", email)
    return None


def confirm_own_email(db: Session, member: Member, typed: TypedCode) -> None:
    """Confirm the address with the code mailed to it, and commit. From now on
    it is the Member's."""
    used = use_code(db, "confirm", typed)
    if used.member_id != member.id:
        raise NotFound("This code isn't for you.")
    change_email(db, member, used.email)
    member.email_confirmed = True
    db.commit()
