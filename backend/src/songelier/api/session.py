"""Logging in and out in this browser."""

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field

from songelier.api.auth import VisitorDep, forget_session_cookie, start_session
from songelier.api.me import MemberOut, member_out
from songelier.deps import Db, MailerDep, SettingsDep
from songelier.people import logins, sessions
from songelier.people.mailed_codes import CodeSent, TypedCode

# Anyone can reach these.
router = APIRouter(prefix="/api/session")


class LoginRequest(BaseModel):
    username: str = Field(max_length=200)
    password: str


@router.post("")
def log_in(
    body: LoginRequest,
    visitor: VisitorDep,
    response: Response,
    db: Db,
    mailer: MailerDep,
    settings: SettingsDep,
) -> MemberOut | CodeSent:
    """Log in, starting a session in a cookie. With a mail server it answers
    202 instead, and the code just mailed is needed too (POST /session/code)."""
    member = logins.check_login(db, visitor, body.username, body.password)
    if mailer.on:
        response.status_code = status.HTTP_202_ACCEPTED
        return logins.mail_login_code(db, visitor, mailer, member)
    start_session(db, visitor, response, settings, member)
    return member_out(member)


@router.post("/code")
def log_in_with_code(
    body: TypedCode,
    visitor: VisitorDep,
    response: Response,
    db: Db,
    settings: SettingsDep,
) -> MemberOut:
    """Finish logging in with the code just mailed."""
    member = logins.check_login_code(db, body)
    start_session(db, visitor, response, settings, member)
    return member_out(member)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def log_out(
    visitor: VisitorDep, response: Response, db: Db, settings: SettingsDep
) -> None:
    """End this browser's session on the server."""
    sessions.log_out(db, visitor)
    forget_session_cookie(response, settings)
