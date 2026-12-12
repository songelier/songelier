"""Members' email addresses, and confirming them.

With a mail server (ADR-0009) every Member needs an address, as their login
codes are mailed there. One they save themselves only counts once they type in
the code mailed to it: a typing mistake would otherwise lock them out, and send
ways into their account to a stranger. One from an Admin is confirmed by the
first mail that proves to reach them.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from songelier.auth import (
    CurrentMember,
    MemberOut,
    current_member,
)
from songelier.deps import Db
from songelier.limits import limit_mail_requests
from songelier.mail import MailerDep, MailError
from songelier.mailed_codes import (
    CodeSent,
    TypedCode,
    cancel_codes,
    send_code,
    use_code,
)
from songelier.members import MemberError, clean_email, password_matches
from songelier.models import Member

router = APIRouter(prefix="/api/me/email", dependencies=[Depends(current_member)])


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


class EmailChange(BaseModel):
    current_password: str
    email: str | None


@router.put("")
def change_my_email(
    body: EmailChange,
    request: Request,
    response: Response,
    member: CurrentMember,
    db: Db,
    mailer: MailerDep,
) -> MemberOut | CodeSent:
    """Change the logged-in Member's email address. It takes their password, as
    ways into their account are sent there.

    With a mail server it answers 202, and nothing changes until they confirm
    the address with the code mailed to it."""
    if not password_matches(member, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong.")
    try:
        email = check_email(body.email, needed=mailer.on)
    except MemberError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    if not mailer.on:
        change_email(db, member, email)
        db.commit()
    elif email is not None and not (member.email_confirmed and email == member.email):
        limit_mail_requests(db, request, "confirm", member.username)
        try:
            sent = send_code(db, mailer, member, "confirm", email)
        except MailError as error:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from None
        response.status_code = status.HTTP_202_ACCEPTED
        return sent
    return MemberOut.model_validate(member, from_attributes=True)


@router.post("/confirm")
def confirm_my_email(body: TypedCode, member: CurrentMember, db: Db) -> MemberOut:
    """Confirm the address with the code mailed to it. From now on it is the
    logged-in Member's."""
    used = use_code(db, "confirm", body)
    if used.member_id != member.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This code isn't for you.")
    change_email(db, member, used.email)
    member.email_confirmed = True
    db.commit()
    return MemberOut.model_validate(member, from_attributes=True)
