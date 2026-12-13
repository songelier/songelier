"""Logging in, with a password and perhaps a code, and changing the password. How
often someone may try is in limits.py, and what follows is a session (sessions.py).

With a mail server (ADR-0009), logging in with a password also takes a code,
mailed to the Member's address. An invite or reset link doesn't, as it comes by
mail or from an Admin: that is the way in when mail doesn't work.
"""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from songelier.errors import NotAllowed, NotLoggedIn
from songelier.mail import Mailer, MailError
from songelier.people.limits import (
    forget_failures,
    limit_mail_requests,
    log_failure,
    start_attempt,
)
from songelier.people.mailed_codes import CodeSent, TypedCode, send_code, use_code
from songelier.people.members import check_own_password, find_member, password_matches
from songelier.people.passwords import hash_password
from songelier.people.sessions import log_out_elsewhere
from songelier.people.visitors import Visitor
from songelier.storage.models import Member, PasswordLink


def check_login(db: Session, visitor: Visitor, username: str, password: str) -> Member:
    """The Member with this username and password, or NotLoggedIn. TooMany after
    too many wrong ones. Not committed."""
    member = find_member(db, username)
    attempt = start_attempt(db, visitor, username, member)
    # Checked first, as it takes as long for a username that nobody has. How long
    # an answer takes would otherwise tell who has an account.
    if not password_matches(member, password) or member is None:
        log_failure("Failed login", visitor, member)
        raise NotLoggedIn("Wrong username or password.")
    forget_failures(db, attempt)
    return member


def mail_login_code(
    db: Session, visitor: Visitor, mailer: Mailer, member: Member
) -> CodeSent:
    """Mail a code to a Member who gave the right password, and commit."""
    db.commit()  # the right password counts, whatever comes of the mail
    if member.email is None:
        # They can't add one here, or a leaked password would be enough.
        raise NotAllowed(
            "Logging in takes a code sent by email, and you have no email address"
            " here yet. Ask an Admin to add it."
        )
    limit_mail_requests(db, visitor, "login", member.username)
    try:
        sent = send_code(db, mailer, member, "login", member.email)
    except MailError as error:
        raise MailError(
            f"The code for logging in couldn't be mailed. {error}"
            " An Admin can give you a link to get in."
        ) from None
    return sent.model_copy(update={"mailed_to": _partly_hidden(sent.mailed_to)})


def _partly_hidden(email: str) -> str:
    """Enough of an address for its owner to know which mailbox to look in."""
    name, _, domain = email.rpartition("@")
    return f"{name[0]}…@{domain}"


def check_login_code(db: Session, typed: TypedCode) -> Member:
    """The Member who was mailed this code to log in. It uses the code up."""
    used = use_code(db, "login", typed)
    member = db.get_one(Member, used.member_id)
    if used.email == member.email:
        member.email_confirmed = True
    return member


def change_password(
    db: Session, visitor: Visitor, member: Member, current: str, new: str
) -> None:
    """Change the Member's password, and commit. Other devices are logged out,
    and a reset link stops working."""
    check_own_password(member, current)
    member.password_hash = hash_password(new, member.username)
    log_out_elsewhere(db, member, visitor)
    db.execute(delete(PasswordLink).where(PasswordLink.member_id == member.id))
    db.commit()
