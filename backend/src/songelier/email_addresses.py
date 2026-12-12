"""Members' email addresses, and confirming them.

Reset links are only mailed to a confirmed address, as a typing mistake would
send a way into an account to a stranger. That stranger gets the confirmation
link too, so it only works for the Member, logged in.
"""

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.orm import Session

from songelier.auth import (
    CurrentMember,
    MemberOut,
    current_member,
    hash_token,
    limit_mail_requests,
)
from songelier.deps import Db
from songelier.mail import MailerDep, MailError
from songelier.members import MemberError, clean_email, password_matches
from songelier.models import EmailConfirmation, Member, utcnow

PAGE = "/confirm-email"
CONFIRMATION_LASTS = timedelta(days=1)

router = APIRouter(prefix="/api/me/email", dependencies=[Depends(current_member)])


def unconfirm(db: Session, member: Member) -> None:
    """Send no reset links to the Member's address until they confirm it."""
    member.email_confirmed = False
    db.execute(
        delete(EmailConfirmation).where(EmailConfirmation.member_id == member.id)
    )


def change_email(db: Session, member: Member, email: str | None) -> None:
    """Change or remove a Member's address; a new one isn't confirmed."""
    email = clean_email(email)
    if email != member.email:
        member.email = email
        unconfirm(db, member)


class EmailChange(BaseModel):
    current_password: str
    email: str | None


class Confirmation(BaseModel):
    token: str


def _out(member: Member) -> MemberOut:
    return MemberOut.model_validate(member, from_attributes=True)


@router.put("")
def change_my_email(body: EmailChange, member: CurrentMember, db: Db) -> MemberOut:
    """Change or remove the logged-in Member's email address. It takes their
    password, as links into their account are sent there (ADR-0009)."""
    if not password_matches(member, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong.")
    try:
        change_email(db, member, body.email)
    except MemberError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    db.commit()
    return _out(member)


@router.post("/send-confirmation", status_code=status.HTTP_204_NO_CONTENT)
def send_confirmation(
    request: Request, member: CurrentMember, db: Db, mailer: MailerDep
) -> None:
    """Mail the logged-in Member a link to confirm their address with, in
    place of any they had."""
    if not mailer.on or member.email is None or member.email_confirmed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "There is nothing to confirm.")
    limit_mail_requests(db, request, "confirm", member.username)
    token = secrets.token_urlsafe(32)
    db.merge(
        EmailConfirmation(
            member_id=member.id,
            token_hash=hash_token(token),
            expires_at=utcnow() + CONFIRMATION_LASTS,
        )
    )
    email, username = member.email, member.username
    db.commit()
    try:
        mailer.send(
            email,
            "Confirm your email address for Songelier",
            f"Hello {username},\n\n"
            "Open this link to confirm that this is your email address:\n\n"
            f"{mailer.address}{PAGE}#{token}\n\n"
            "It works for 1 day. Once confirmed, Songelier can send you a link"
            " here if you forget your password.\n\n"
            "If this isn't for you, someone made a typing mistake. You can"
            " ignore this mail.\n",
        )
    except MailError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from None


@router.post("/confirm")
def confirm(body: Confirmation, member: CurrentMember, db: Db) -> MemberOut:
    """Confirm the logged-in Member's address with the link mailed to it."""
    used = db.scalar(
        delete(EmailConfirmation)
        .where(
            EmailConfirmation.member_id == member.id,
            EmailConfirmation.token_hash == hash_token(body.token),
            EmailConfirmation.expires_at > utcnow(),
        )
        .returning(EmailConfirmation.member_id)
    )
    if used is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "This link doesn't work here. You can get a new one in Settings.",
        )
    member.email_confirmed = True
    db.commit()
    return _out(member)
