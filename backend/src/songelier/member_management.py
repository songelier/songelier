"""Member management: Admins add Members, reset their passwords, grant or
revoke the admin property, revoke their API keys and remove them. There is
always at least one Admin, and nobody removes themselves.

Resetting a Member's password logs them out everywhere, phone apps included:
it revokes their API keys too, for a Member who lost control of their account
or their phone (ADR-0007). A Member changing their own password keeps them.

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

from songelier.auth import Db, require_admin, reset_views
from songelier.inbox import StorageDep
from songelier.members import (
    MemberColor,
    MemberError,
    create_member,
    hash_password,
)
from songelier.models import (
    ApiKey,
    Job,
    LibraryEntry,
    LoginSession,
    Member,
    Playlist,
    Track,
)

LAST_ADMIN = "There must always be at least one Admin."


current_admin = require_admin("Only Admins can manage Members.")
CurrentAdmin = Annotated[Member, Depends(current_admin)]

router = APIRouter(prefix="/api/members", dependencies=[Depends(current_admin)])


class MemberRow(BaseModel):
    id: int
    username: str
    admin: bool
    color: MemberColor
    created_at: datetime
    last_seen_at: datetime | None
    songs: int  # in their Library
    playlists: int
    imported: int  # songs they brought into the Collection
    inbox: int  # songs waiting in their Inbox
    api_keys: int  # phone apps they can log in to


class MemberList(BaseModel):
    members: list[MemberRow]


class NewMember(BaseModel):
    username: str
    password: str
    admin: bool = False


class AdminChange(BaseModel):
    admin: bool


class NewPassword(BaseModel):
    password: str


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
    return [
        MemberRow(
            id=m.id,
            username=m.username,
            admin=m.admin,
            color=MemberColor(m.color),
            created_at=m.created_at,
            last_seen_at=m.last_seen_at,
            songs=songs.get(m.id, 0),
            playlists=playlists.get(m.id, 0),
            imported=imported.get(m.id, 0),
            inbox=inbox.get(m.id, 0),
            api_keys=api_keys.get(m.id, 0),
        )
        for m in members
    ]


def _member(db: Session, member_id: int) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such Member.")
    return member


def _is_last_admin(db: Session, member: Member) -> bool:
    admins = db.scalar(select(func.count()).where(Member.admin.is_(True)))
    return member.admin and admins == 1


def _refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, message)


@router.get("")
def list_members(db: Db) -> MemberList:
    """Every Member by name, with what they hold."""
    members = list(db.scalars(select(Member).order_by(func.lower(Member.username))))
    return MemberList(members=_rows(db, members))


@router.post("", status_code=status.HTTP_201_CREATED)
def add_member(body: NewMember, db: Db) -> MemberRow:
    """A new Member, with a first password they can change in Settings."""
    try:
        member = create_member(db, body.username, body.password, admin=body.admin)
    except MemberError as error:
        raise _refuse(str(error)) from None
    db.commit()
    return _rows(db, [member])[0]


@router.patch("/{member_id}")
def change_admin(member_id: int, body: AdminChange, db: Db) -> MemberRow:
    """Grant or revoke the admin property, never from the last Admin."""
    member = _member(db, member_id)
    if not body.admin and _is_last_admin(db, member):
        raise _refuse(LAST_ADMIN)
    member.admin = body.admin
    db.commit()
    return _rows(db, [member])[0]


@router.post("/{member_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(member_id: int, body: NewPassword, db: Db) -> Response:
    """Give a Member a new password, and log them out everywhere, phone apps
    included."""
    member = _member(db, member_id)
    try:
        member.password_hash = hash_password(body.password)
    except MemberError as error:
        raise _refuse(str(error)) from None
    db.execute(delete(LoginSession).where(LoginSession.member_id == member.id))
    db.execute(delete(ApiKey).where(ApiKey.member_id == member.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    for track in waiting:
        storage.discard_from_inbox(track.path)
        db.delete(track)
    db.delete(member)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
