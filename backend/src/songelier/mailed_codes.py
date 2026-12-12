"""Codes mailed to Members, which show that they can read the mail sent to an
address: to log in, and to confirm a new address (ADR-0009).

A code is short, to be typed, so it only works together with the token that the
browser asking for it got, for a few minutes and a few tries. Only hashes are
stored, the code's together with the token: there are too few codes to hide one
on its own.
"""

import secrets
from datetime import datetime, timedelta
from typing import Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import Row, delete, update
from sqlalchemy.orm import Session

from songelier.mail import Mailer
from songelier.models import MailedCode, Member, utcnow
from songelier.tokens import hash_token

CodeKind = Literal["login", "confirm"]
CODE_LASTS = timedelta(minutes=10)
MAX_TRIES = 5


class CodeSent(BaseModel):
    """What the browser needs, together with the code, to go on."""

    token: str
    mailed_to: str  # partly hidden when logging in
    expires_at: datetime


class TypedCode(BaseModel):
    token: str
    code: str = Field(max_length=100)


def _mail(kind: CodeKind, username: str, code: str) -> tuple[str, str]:
    """The subject and text. The code comes first, so that a phone shows it
    without opening the mail."""
    if kind == "login":
        return "Your code to log in to Songelier", (
            f"{code} is your code to log in to Songelier as {username}.\n\n"
            "Type it in where you are logging in. It works for 10 minutes. Don't"
            " give it to anyone.\n\n"
            "If you aren't logging in, someone else knows your password. They"
            " can't get in without this code, but choose a new password soon.\n"
        )
    return "Confirm your email address for Songelier", (
        f"{code} is the code to confirm this email address for Songelier, for"
        f" {username}.\n\n"
        "Type it in under Settings, where you saved the address. It works for"
        " 10 minutes.\n\n"
        "If this isn't for you, someone made a typing mistake. You can ignore"
        " this mail.\n"
    )


def send_code(
    db: Session, mailer: Mailer, member: Member, kind: CodeKind, email: str
) -> CodeSent:
    """Mail the Member a code, and commit. Raises MailError."""
    token = secrets.token_urlsafe(32)
    code = f"{secrets.randbelow(1_000_000):06}"
    now = utcnow()
    expires_at = now + CODE_LASTS
    db.execute(delete(MailedCode).where(MailedCode.expires_at <= now))
    db.add(
        MailedCode(
            token_hash=hash_token(token),
            code_hash=_hash_code(token, code),
            member_id=member.id,
            kind=kind,
            email=email,
            expires_at=expires_at,
        )
    )
    subject, text = _mail(kind, member.username, code)
    db.commit()  # a slow mail server mustn't keep others from writing
    mailer.send(email, subject, text)
    return CodeSent(token=token, mailed_to=email, expires_at=expires_at)


def _hash_code(token: str, code: str) -> str:
    return hash_token(f"{token} {code}")


def use_code(db: Session, kind: CodeKind, typed: TypedCode) -> Row[int, str]:
    """Use up a code: its Member's id and the address it was mailed to. With
    400 for a wrong code, and 404 once no code works with this token."""
    this_one = MailedCode.token_hash == hash_token(typed.token)
    # Counted before looking, so that guesses at the same moment all count.
    mailed = db.execute(
        update(MailedCode)
        .where(
            this_one,
            MailedCode.kind == kind,
            MailedCode.expires_at > utcnow(),
            MailedCode.tries < MAX_TRIES,
        )
        .values(tries=MailedCode.tries + 1)
        .returning(MailedCode.code_hash, MailedCode.tries)
    ).one_or_none()
    db.commit()
    gone = HTTPException(
        status.HTTP_404_NOT_FOUND, "This code no longer works. Ask for a new one."
    )
    if mailed is None:
        raise gone
    code = "".join(typed.code.split())
    if not secrets.compare_digest(mailed.code_hash, _hash_code(typed.token, code)):
        if mailed.tries >= MAX_TRIES:
            raise gone
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "That isn't the code. Look in the newest mail from Songelier.",
        )
    # Of two uses at the same moment, only one finds the code to delete.
    used = db.execute(
        delete(MailedCode)
        .where(this_one)
        .returning(MailedCode.member_id, MailedCode.email)
    ).one_or_none()
    if used is None:
        raise gone
    return used


def cancel_codes(db: Session, member: Member) -> None:
    """Stop the Member's codes from working, as their password or address
    changes."""
    db.execute(delete(MailedCode).where(MailedCode.member_id == member.id))
