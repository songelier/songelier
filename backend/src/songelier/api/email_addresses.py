"""The logged-in Member's email address, and confirming it."""

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from songelier.api.auth import CurrentMember, VisitorDep, current_member
from songelier.api.me import MemberOut, member_out
from songelier.deps import Db, MailerDep
from songelier.people.email_addresses import change_own_email, confirm_own_email
from songelier.people.mailed_codes import CodeSent, TypedCode

router = APIRouter(prefix="/api/me/email", dependencies=[Depends(current_member)])


class EmailChange(BaseModel):
    current_password: str
    email: str | None


@router.put("")
def change_my_email(
    body: EmailChange,
    visitor: VisitorDep,
    response: Response,
    member: CurrentMember,
    db: Db,
    mailer: MailerDep,
) -> MemberOut | CodeSent:
    """Change the logged-in Member's email address. It takes their password, as
    ways into their account are sent there.

    With a mail server it answers 202, and nothing changes until they confirm
    the address with the code mailed to it."""
    sent = change_own_email(
        db, visitor, mailer, member, body.current_password, body.email
    )
    if sent:
        response.status_code = status.HTTP_202_ACCEPTED
        return sent
    return member_out(member)


@router.post("/confirm")
def confirm_my_email(body: TypedCode, member: CurrentMember, db: Db) -> MemberOut:
    """Confirm the address with the code mailed to it. From now on it is the
    logged-in Member's."""
    confirm_own_email(db, member, body)
    return member_out(member)
