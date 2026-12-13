"""The Members page, for Admins. Removing a Member removes what is theirs alone,
also the songs in their Inbox; what they Imported into the Collection stays."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from songelier.api.auth import require_admin
from songelier.deps import Db, MailerDep, StorageDep
from songelier.people import member_management
from songelier.people.member_management import (
    MemberRow,
    MemberWithLink,
    find,
    row,
    rows,
)
from songelier.people.members import reset_views
from songelier.storage.models import Member

current_admin = require_admin("Only Admins can manage Members.")
CurrentAdmin = Annotated[Member, Depends(current_admin)]

router = APIRouter(prefix="/api/members", dependencies=[Depends(current_admin)])


class MemberList(BaseModel):
    members: list[MemberRow]


class NewMember(BaseModel):
    username: str
    email: str | None = None
    admin: bool = False
    send: bool = False  # mail them the link


class MemberChange(BaseModel):
    """What to change; anything left out stays. No email address removes it."""

    admin: bool | None = None
    email: str | None = None


class LinkRequest(BaseModel):
    log_out: bool = False  # everywhere, now, and not when the link is used
    send: bool = False  # mail them the link


@router.get("")
def list_members(db: Db) -> MemberList:
    """Every Member by name, with what they hold."""
    return MemberList(members=rows(db))


@router.post("", status_code=status.HTTP_201_CREATED)
def add_member(body: NewMember, db: Db, mailer: MailerDep) -> MemberWithLink:
    """A new Member, and the invite link to send them, or mailed to them."""
    return member_management.add_member(
        db, mailer, body.username, email=body.email, admin=body.admin, send=body.send
    )


@router.patch("/{member_id}")
def change_member(
    member_id: int,
    body: MemberChange,
    admin: CurrentAdmin,
    db: Db,
    mailer: MailerDep,
) -> MemberRow:
    """Grant or revoke the admin property, never from the last Admin, or change
    a Member's email address. It can't be removed on an instance that mails."""
    member = find(db, member_id)
    if body.admin is not None:
        member_management.set_admin(db, member, body.admin)
    if "email" in body.model_fields_set:
        member_management.set_email(db, mailer, admin, member, body.email)
    db.commit()
    return row(db, member)


@router.post("/{member_id}/link", status_code=status.HTTP_201_CREATED)
def new_link(
    member_id: int,
    body: LinkRequest,
    admin: CurrentAdmin,
    db: Db,
    mailer: MailerDep,
) -> MemberWithLink:
    """A new link for a Member to choose a password with, in place of any they
    had: an invite link if they haven't joined yet, or else a reset link. With
    `log_out`, their password, sessions and API keys stop working now, and
    their address is no longer confirmed: whoever took over the account may
    have the mailbox too, or have put in their own."""
    return member_management.new_link(
        db, mailer, admin, find(db, member_id), log_out=body.log_out, send=body.send
    )


@router.post("/{member_id}/revoke-api-keys")
def revoke_api_keys(member_id: int, db: Db) -> MemberRow:
    """Revoke all of a Member's API keys, for a lost phone: every phone app
    using one stops working at once. They can make new ones in Settings."""
    member = find(db, member_id)
    member_management.revoke_api_keys(db, member)
    return row(db, member)


@router.post("/{member_id}/reset-views", status_code=status.HTTP_204_NO_CONTENT)
def reset_member_views(member_id: int, db: Db) -> Response:
    """Put a Member's views back to the defaults, for one who got lost."""
    reset_views(find(db, member_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    member_id: int, admin: CurrentAdmin, db: Db, storage: StorageDep
) -> Response:
    """Remove a Member and everything that is theirs alone (see above)."""
    member_management.remove_member(db, storage, admin, find(db, member_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
