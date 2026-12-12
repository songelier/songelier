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
from songelier.deps import Db, StorageDep
from songelier.members import (
    MemberColor,
    MemberError,
    clean_email,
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
from songelier.password_links import NewLink, make_link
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


class MemberChange(BaseModel):
    """What to change; anything left out stays. No email address removes it."""

    admin: bool | None = None
    email: str | None = None


class LinkRequest(BaseModel):
    log_out: bool = False  # everywhere, now, and not when the link is used


class MemberWithLink(BaseModel):
    """The Member and the link just made for them, shown this once."""

    member: MemberRow
    link: str  # on this instance: "/set-password#..."
    expires_at: datetime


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
def add_member(body: NewMember, db: Db) -> MemberWithLink:
    """A new Member, and the invite link to send them."""
    try:
        member = create_member(db, body.username, admin=body.admin, email=body.email)
    except MemberError as error:
        raise _refuse(str(error)) from None
    link = make_link(db, member)
    db.commit()
    return _with_link(db, member, link)


def _with_link(db: Session, member: Member, link: NewLink) -> MemberWithLink:
    return MemberWithLink(
        member=_rows(db, [member])[0], link=link.path, expires_at=link.expires_at
    )


@router.patch("/{member_id}")
def change_member(
    member_id: int, body: MemberChange, admin: CurrentAdmin, db: Db
) -> MemberRow:
    """Grant or revoke the admin property, never from the last Admin, or change
    a Member's email address."""
    member = _member(db, member_id)
    if body.admin is not None:
        if not body.admin and _is_last_admin(db, member):
            raise _refuse(LAST_ADMIN)
        member.admin = body.admin
    if "email" in body.model_fields_set:
        if member.id == admin.id:
            raise _refuse("You change your own email address in Settings.")
        try:
            member.email = clean_email(body.email)
        except MemberError as error:
            raise _refuse(str(error)) from None
    db.commit()
    return _rows(db, [member])[0]


@router.post("/{member_id}/link", status_code=status.HTTP_201_CREATED)
def new_link(
    member_id: int, body: LinkRequest, admin: CurrentAdmin, db: Db
) -> MemberWithLink:
    """A new link for a Member to choose a password with, in place of any they
    had: an invite link if they haven't joined yet, or else a reset link. With
    `log_out`, their password, sessions and API keys stop working now."""
    member = _member(db, member_id)
    if member.id == admin.id:
        # It would get around the current password, which Settings asks for.
        raise _refuse("You change your own password in Settings.")
    link = make_link(db, member)
    if body.log_out:
        member.password_hash = None
        log_out_everywhere(db, member)
    db.commit()
    return _with_link(db, member, link)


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
            Job.member_id == member.id, Job.status.in_(("queued", "running"))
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
