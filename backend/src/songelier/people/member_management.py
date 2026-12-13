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

from collections.abc import Sequence
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session

from songelier.errors import Conflict, NotFound, Refused
from songelier.jobs import UNDER_WAY
from songelier.mail import Mailer, MailError
from songelier.music.tracks import delete_tracks
from songelier.people.email_addresses import change_email, check_email, unconfirm
from songelier.people.members import MemberColor, create_member, has_joined
from songelier.people.password_links import NewLink, can_mail, mail_link, make_link
from songelier.people.sessions import log_out_everywhere
from songelier.storage.files import Storage
from songelier.storage.models import (
    ApiKey,
    Job,
    LibraryEntry,
    Member,
    PasswordLink,
    Playlist,
    Track,
)

LAST_ADMIN = "There must always be at least one Admin."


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


def rows(db: Session) -> list[MemberRow]:
    """Every Member by name, with what they hold."""
    members = db.scalars(select(Member).order_by(func.lower(Member.username)))
    return _rows(db, members.all())


def row(db: Session, member: Member) -> MemberRow:
    return _rows(db, [member])[0]


def _rows(db: Session, members: Sequence[Member]) -> list[MemberRow]:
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


def find(db: Session, member_id: int) -> Member:
    member = db.get(Member, member_id)
    if member is None:
        raise NotFound("No such Member.")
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


def add_member(
    db: Session,
    mailer: Mailer,
    username: str,
    *,
    email: str | None,
    admin: bool,
    send: bool,
) -> MemberWithLink:
    """A new Member, and the invite link to send them, or mailed to them."""
    email = check_email(email, needed=mailer.on)
    member = create_member(db, username, admin=admin, email=email)
    return _with_link(db, member, make_link(db, member), mailer if send else None)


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
        member=row(db, member),
        link=None if mailed_to else link.path,
        expires_at=link.expires_at,
        mailed_to=mailed_to,
        mail_problem=problem,
    )


def set_admin(db: Session, member: Member, admin: bool) -> None:
    """Grant or revoke the admin property, never from the last Admin. Not
    committed."""
    if not admin and _is_last_admin(db, member):
        raise Refused(LAST_ADMIN)
    member.admin = admin


def set_email(
    db: Session, mailer: Mailer, admin: Member, member: Member, email: str | None
) -> None:
    """Change another Member's email address. It can't be removed on an instance
    that mails. Not committed."""
    if member.id == admin.id:
        raise Refused("You change your own email address in Settings.")
    change_email(db, member, check_email(email, needed=mailer.on))


def new_link(
    db: Session,
    mailer: Mailer,
    admin: Member,
    member: Member,
    *,
    log_out: bool,
    send: bool,
) -> MemberWithLink:
    """A new link for a Member to choose a password with, in place of any they
    had: an invite link if they haven't joined yet, or else a reset link. With
    `log_out`, their password, sessions and API keys stop working now, and
    their address is no longer confirmed: whoever took over the account may
    have the mailbox too, or have put in their own."""
    if member.id == admin.id:
        # It would get around the current password, which Settings asks for.
        raise Refused("You change your own password in Settings.")
    link = make_link(db, member)
    if log_out:
        member.password_hash = None
        log_out_everywhere(db, member)
        unconfirm(db, member)
    by_mail = send and not log_out
    return _with_link(db, member, link, mailer if by_mail else None)


def revoke_api_keys(db: Session, member: Member) -> None:
    """Revoke all of a Member's API keys, and commit."""
    db.execute(delete(ApiKey).where(ApiKey.member_id == member.id))
    db.commit()


def remove_member(db: Session, storage: Storage, admin: Member, member: Member) -> None:
    """Remove a Member and everything that is theirs alone (see above)."""
    if member.id == admin.id:
        raise Refused("You can't remove yourself. Another Admin can.")
    if _is_last_admin(db, member):
        raise Refused(LAST_ADMIN)
    busy = db.scalar(
        select(func.count()).where(
            Job.member_id == member.id, Job.status.in_(UNDER_WAY)
        )
    )
    if busy:
        raise Conflict(
            f"{member.username} has work in progress, such as an Import."
            " Try again when it's done.",
        )
    waiting = db.scalars(
        select(Track).where(Track.imported_by_id == member.id, Track.in_inbox.is_(True))
    )
    delete_tracks(db, storage, waiting.all())
    db.delete(member)
    db.commit()
