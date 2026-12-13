"""Choosing a password with an invite link or a reset link. Anyone can reach these:
the link is what lets them in."""

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field

from songelier.api.auth import VisitorDep, start_session
from songelier.api.me import MemberOut, member_out
from songelier.deps import Db, MailerDep, SettingsDep
from songelier.people import password_links
from songelier.people.members import has_joined

router = APIRouter(prefix="/api/password-links")


class ForgottenPassword(BaseModel):
    username: str = Field(max_length=200)


@router.post("/request", status_code=status.HTTP_202_ACCEPTED)
def request_link(
    body: ForgottenPassword, visitor: VisitorDep, db: Db, mailer: MailerDep
) -> None:
    """Mail a reset link to a Member who forgot their password, if they have a
    confirmed address. The answer doesn't tell: all that depends on the
    username happens afterwards."""
    password_links.request_link(db, visitor, mailer, body.username)


class OpenedLink(BaseModel):
    token: str


class UsedLink(OpenedLink):
    password: str


class LinkOut(BaseModel):
    username: str
    invited: bool  # rather than resetting a password


@router.post("/open")
def open_link(body: OpenedLink, db: Db) -> LinkOut:
    """Whose link it is. It can still be used after this."""
    member = password_links.whose_link(db, body.token)
    return LinkOut(username=member.username, invited=not has_joined(member))


@router.post("/use")
def use_link(
    body: UsedLink,
    visitor: VisitorDep,
    response: Response,
    db: Db,
    settings: SettingsDep,
) -> MemberOut:
    """Choose a password with a link, which uses it up, and log in. The
    Member's other devices and their phone apps are logged out."""
    member = password_links.use_link(db, body.token, body.password)
    start_session(db, visitor, response, settings, member)
    return member_out(member)
