"""Member management: Admins add Members, make the links with which they
choose a password, grant or revoke the admin property, revoke their API keys
and remove them. There is always at least one Admin who can log in, and nobody
removes themselves.

A reset link changes nothing until it is used, unless the Admin logs the Member
out everywhere at once, for one who lost control of their account.

Removing a Member removes what is theirs alone: sessions, API keys, Library
entries, Playlists and jobs (the database cascades), and the songs waiting in
their Inbox, files and all (ADR-0005). The songs they Imported into the
Collection stay, with "Imported by" left empty.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session

from songelier.auth import log_out_everywhere, require_admin, reset_views
from songelier.deps import Db, MailerDep, StorageDep
from songelier.email_addresses import change_email, check_email, unconfirm
from songelier.jobs import UNDER_WAY
from songelier.mail import Mailer, MailError
from songelier.members import (
    MemberColor,
    MemberError,
    create_member,
    has_joined,
)
from songelier.models import (
    ApiKey,
    Job,
    LibraryEntry,
    Member,
    PasswordLink,
    Playlist,
    Track,
)
from songelier.password_links import NewLink, can_mail, mail_link, make_link
from songelier.tracks import delete_tracks

LAST_ADMIN = "There must always be at least one Admin."


current_admin = require_admin("Only Admins can manage Members.")
CurrentAdmin = Annotated[Member, Depends(current_admin)]

router = APIRouter(prefix="/api/members", dependencies=[Depends(current_admin)])


class MemberRow(BaseModel):
    id: int
    username: str
    admin: bool
    email: str | None
    email_confirmed: bool
    color: MemberColor
    created_at: datetime
    last_seen_at: datetime | None
    songs: int  # in their Library
    playlists: int
    imported: int  # songs they brought into the Collection
    inbox: int  # songs waiting in their Inbox
    api_keys: int  # phone apps they can log in to
    invited: bool  # they haven't chosen a password yet, and never had one
    can_log_in: bool  # they have a password
    link_expires_at: datetime | None  # of their invite or reset link, if any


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


class MemberWithLink(BaseModel):
    """The Member and the link just made for them. It is shown this once, and
    only if it wasn't mailed."""

    member: MemberRow
    link: str | None  # on this instance: "/set-password#..."
    expires_at: datetime
    mailed_to: str | None = None
    mail_problem: str | None = None  # why it couldn't be mailed


def _counts(db: Session, statement: Select) -> dict[int, int]:
    """Counts by Member id, from a (member id, count) query."""
    return {key: count for key, count in db.execute(statement) if key is not None}


def _rows(db: Session, members: list[Member]) -> list[MemberRow]:
    songs = _counts(
        db,
        select(LibraryEntry.member_id, func.count()).group_by(LibraryEntry.member_id),
    )
    playlists = _counts(
        db, select(Playlist.member_id, func.count()).group_by(Playlist.member_id)
    )
    by_importer = select(Track.imported_by_id, func.count()).group_by(
        Track.imported_by_id
    )
    imported = _counts(db, by_importer.where(Track.in_inbox.is_(False)))
    inbox = _counts(db, by_importer.where(Track.in_inbox.is_(True)))
    api_keys = _counts(
        db, select(ApiKey.member_id, func.count()).group_by(ApiKey.member_id)
    )
    links = {
        link.member_id: link.expires_at for link in db.scalars(select(PasswordLink))
    }
    return [
        MemberRow(
            id=m.id,
            username=m.username,
            admin=m.admin,
            email=m.email,
            email_confirmed=m.email_confirmed,
            color=MemberColor(m.color),
            created_at=m.created_at,
            last_seen_at=m.last_seen_at,
            songs=songs.get(m.id, 0),
            playlists=playlists.get(m.id, 0),
            imported=imported.get(m.id, 0),
            inbox=inbox.get(m.id, 0),
            api_keys=api_keys.get(m.id, 0),
            invited=not has_joined(m),
            can_log_in=m.password_hash is not None,
            link_expires_at=links.get(m.id),
        )
        for m in members
    ]


def _member(db: Session, member_id: int) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such Member.")
    return member


def _is_last_admin(db: Session, member: Member) -> bool:
    """Whether no Admin who can log in would be left without this one."""
    others = db.scalar(
        select(func.count()).where(
            Member.admin.is_(True),
            Member.password_hash.is_not(None),
            Member.id != member.id,
        )
    )
    return member.admin and not others


def _refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, message)


@router.get("")
def list_members(db: Db) -> MemberList:
    """Every Member by name, with what they hold."""
    members = list(db.scalars(select(Member).order_by(func.lower(Member.username))))
    return MemberList(members=_rows(db, members))


@router.post("", status_code=status.HTTP_201_CREATED)
def add_member(body: NewMember, db: Db, mailer: MailerDep) -> MemberWithLink:
    """A new Member, and the invite link to send them, or mailed to them."""
    try:
        email = check_email(body.email, needed=mailer.on)
        member = create_member(db, body.username, admin=body.admin, email=email)
    except MemberError as error:
        raise _refuse(str(error)) from None
    return _with_link(db, member, make_link(db, member), mailer if body.send else None)


def _with_link(
    db: Session, member: Member, link: NewLink, mailer: Mailer | None
) -> MemberWithLink:
    """Commit, and mail the link when there is a mailer. If that fails, the
    Admin gets the link to pass on after all."""
    mailed_to = problem = None
    if mailer and can_mail(member):
        try:
            mailed_to = mail_link(db, mailer, member, link)
        except MailError as error:
            problem = str(error)
    elif mailer:
        problem = "They have no confirmed email address."
    db.commit()
    return MemberWithLink(
        member=_rows(db, [member])[0],
        link=None if mailed_to else link.path,
        expires_at=link.expires_at,
        mailed_to=mailed_to,
        mail_problem=problem,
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
    member = _member(db, member_id)
    if body.admin is not None:
        if not body.admin and _is_last_admin(db, member):
            raise _refuse(LAST_ADMIN)
        member.admin = body.admin
    if "email" in body.model_fields_set:
        if member.id == admin.id:
            raise _refuse("You change your own email address in Settings.")
        try:
            change_email(db, member, check_email(body.email, needed=mailer.on))
        except MemberError as error:
            raise _refuse(str(error)) from None
    db.commit()
    return _rows(db, [member])[0]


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
    member = _member(db, member_id)
    if member.id == admin.id:
        # It would get around the current password, which Settings asks for.
        raise _refuse("You change your own password in Settings.")
    link = make_link(db, member)
    if body.log_out:
        member.password_hash = None
        log_out_everywhere(db, member)
        unconfirm(db, member)
    by_mail = body.send and not body.log_out
    return _with_link(db, member, link, mailer if by_mail else None)


@router.post("/{member_id}/revoke-api-keys")
def revoke_api_keys(member_id: int, db: Db) -> MemberRow:
    """Revoke all of a Member's API keys, for a lost phone: every phone app
    using one stops working at once. They can make new ones in Settings."""
    member = _member(db, member_id)
    db.execute(delete(ApiKey).where(ApiKey.member_id == member.id))
    db.commit()
    return _rows(db, [member])[0]


@router.post("/{member_id}/reset-views", status_code=status.HTTP_204_NO_CONTENT)
def reset_member_views(member_id: int, db: Db) -> Response:
    """Put a Member's views back to the defaults, for one who got lost."""
    reset_views(_member(db, member_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    member_id: int, admin: CurrentAdmin, db: Db, storage: StorageDep
) -> Response:
    """Remove a Member and everything that is theirs alone (see above)."""
    member = _member(db, member_id)
    if member.id == admin.id:
        raise _refuse("You can't remove yourself. Another Admin can.")
    if _is_last_admin(db, member):
        raise _refuse(LAST_ADMIN)
    busy = db.scalar(
        select(func.count()).where(
            Job.member_id == member.id, Job.status.in_(UNDER_WAY)
        )
    )
    if busy:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"{member.username} has work in progress, such as an Import."
            " Try again when it's done.",
        )
    waiting = db.scalars(
        select(Track).where(Track.imported_by_id == member.id, Track.in_inbox.is_(True))
    )
    delete_tracks(db, storage, waiting.all())
    db.delete(member)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
