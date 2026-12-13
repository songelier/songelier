"""A Member's own Playlists: ordered lists of songs from their Library, in
which the same song may appear more than once. Nobody else sees them.

Adding a Collection song to a Playlist adds it to the Library too. Removing
it from the Library removes it from the Playlists: each entry points at the
Library entry, and the database cascades (see PlaylistEntry).

The changes are made here for the web app and phone apps alike
(`subsonic.playlists`), and each notes when the Playlist changed.
"""

from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member
from songelier.deps import Db
from songelier.library import add_to_library
from songelier.models import Member, Playlist, PlaylistEntry, Track, utcnow
from songelier.track_lists import TrackRow, tracks_by_id

router = APIRouter(prefix="/api/playlists", dependencies=[Depends(current_member)])

LONGEST_NAME = 200
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=LONGEST_NAME),
]


class PlaylistSummary(BaseModel):
    id: int
    name: str
    songs: int
    seconds: float


class Playlists(BaseModel):
    playlists: list[PlaylistSummary]


class EntryRow(TrackRow):
    """A song in a Playlist; ``entry_id`` tells repeats apart."""

    entry_id: int


class PlaylistOut(PlaylistSummary):
    entries: list[EntryRow]


class NewPlaylist(BaseModel):
    name: Name
    track_ids: list[int] = []


class Rename(BaseModel):
    name: Name


class AddSongs(BaseModel):
    track_ids: list[int]
    before: int | None = None  # an entry id; None adds at the end


class Entries(BaseModel):
    entry_ids: list[int]


class Move(BaseModel):
    entry_ids: list[int]
    before: int | None = None  # an entry id; None moves to the end


def own_playlist(db: Session, member: Member, playlist_id: int) -> Playlist:
    """One of the Member's own Playlists; 404 for anyone else's."""
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.member_id != member.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such Playlist.")
    return playlist


def playlist_entries(db: Session, playlist: Playlist) -> list[PlaylistEntry]:
    return list(
        db.scalars(
            select(PlaylistEntry)
            .where(PlaylistEntry.playlist_id == playlist.id)
            .order_by(PlaylistEntry.position)
        )
    )


def playlist_songs(
    db: Session, member: Member, playlist: Playlist
) -> list[tuple[PlaylistEntry, TrackRow]]:
    """A Playlist's entries with their songs, in order, repeats included."""
    entries = playlist_entries(db, playlist)
    ids = list({e.track_id for e in entries})
    rows = {row.id: row for row in tracks_by_id(db, member, ids)}
    return [(e, rows[e.track_id]) for e in entries]


class PlaylistTotals(NamedTuple):
    playlist: Playlist
    songs: int
    seconds: float
    cover_track_id: int | None  # the earliest-added song with artwork


def own_playlists(db: Session, member: Member) -> list[PlaylistTotals]:
    """The Member's Playlists by name, case ignored."""
    rows = db.execute(
        select(
            Playlist,
            func.count(PlaylistEntry.id),
            func.coalesce(func.sum(Track.seconds), 0.0),
            func.min(Track.id).filter(Track.has_artwork),
        )
        .outerjoin(PlaylistEntry, PlaylistEntry.playlist_id == Playlist.id)
        .outerjoin(Track, Track.id == PlaylistEntry.track_id)
        .where(Playlist.member_id == member.id)
        .group_by(Playlist.id)
        .order_by(func.lower(Playlist.name), Playlist.id)
    )
    return [PlaylistTotals(*row) for row in rows]


def _check_in(entries: list[PlaylistEntry], ids: list[int]) -> None:
    if not set(ids) <= {e.id for e in entries}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Not in this Playlist.")


def _place(
    entries: list[PlaylistEntry], placed: list[PlaylistEntry], before: int | None
) -> None:
    """Put the placed entries, in their order, above the entry ``before`` (or
    at the end), and number them all again. When ``before`` is one of the
    placed entries, they go above the first entry below it that isn't."""
    ids = {e.id for e in placed}
    rest = [e for e in entries if e.id not in ids]
    at = len(rest)
    if before is not None:
        start = next(i for i, e in enumerate(entries) if e.id == before)
        below = [e for e in entries[start:] if e.id not in ids]
        if below:
            at = rest.index(below[0])
    for position, entry in enumerate(rest[:at] + placed + rest[at:]):
        entry.position = position


def _out(db: Session, member: Member, playlist: Playlist) -> PlaylistOut:
    out = [
        EntryRow(**row.model_dump(), entry_id=entry.id)
        for entry, row in playlist_songs(db, member, playlist)
    ]
    return PlaylistOut(
        id=playlist.id,
        name=playlist.name,
        songs=len(out),
        seconds=sum(row.seconds for row in out),
        entries=out,
    )


def add_songs_to(
    db: Session,
    member: Member,
    playlist: Playlist,
    track_ids: list[int],
    before: int | None = None,
) -> None:
    """Add songs above an entry, or at the end; songs it already holds are
    simply added again (ADR-0001). Collection songs not yet in the Library
    are added to it. Not committed."""
    entries = playlist_entries(db, playlist)
    if before is not None:
        _check_in(entries, [before])
    add_to_library(db, member, track_ids)
    new = [
        PlaylistEntry(
            playlist_id=playlist.id, member_id=member.id, track_id=t, position=0
        )
        for t in track_ids
    ]
    db.add_all(new)
    _place(entries + new, new, before)
    playlist.changed_at = utcnow()


def new_playlist(
    db: Session, member: Member, name: str, track_ids: list[int]
) -> Playlist:
    """A new Playlist, optionally with songs. Not committed."""
    playlist = Playlist(member_id=member.id, name=name)
    db.add(playlist)
    db.flush()
    add_songs_to(db, member, playlist, track_ids)
    return playlist


def rename(playlist: Playlist, name: str) -> None:
    playlist.name = name
    playlist.changed_at = utcnow()


def remove_entries_from(db: Session, playlist: Playlist, entry_ids: list[int]) -> None:
    """Take entries out of the Playlist; the songs stay in the Library. Not
    committed."""
    entries = playlist_entries(db, playlist)
    _check_in(entries, entry_ids)
    db.execute(delete(PlaylistEntry).where(PlaylistEntry.id.in_(entry_ids)))
    kept = [e for e in entries if e.id not in set(entry_ids)]
    for position, entry in enumerate(kept):
        entry.position = position
    playlist.changed_at = utcnow()


@router.get("")
def list_playlists(member: CurrentMember, db: Db) -> Playlists:
    return Playlists(
        playlists=[
            PlaylistSummary(
                id=p.playlist.id, name=p.playlist.name, songs=p.songs, seconds=p.seconds
            )
            for p in own_playlists(db, member)
        ]
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_playlist(body: NewPlaylist, member: CurrentMember, db: Db) -> PlaylistOut:
    """A new Playlist, optionally with songs (such as the selected ones)."""
    playlist = new_playlist(db, member, body.name, body.track_ids)
    db.commit()
    return _out(db, member, playlist)


@router.get("/{playlist_id}")
def get_playlist(playlist_id: int, member: CurrentMember, db: Db) -> PlaylistOut:
    return _out(db, member, own_playlist(db, member, playlist_id))


@router.patch("/{playlist_id}")
def rename_playlist(
    playlist_id: int, body: Rename, member: CurrentMember, db: Db
) -> PlaylistOut:
    playlist = own_playlist(db, member, playlist_id)
    rename(playlist, body.name)
    db.commit()
    return _out(db, member, playlist)


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_playlist(playlist_id: int, member: CurrentMember, db: Db) -> Response:
    """Delete the Playlist. Its songs stay in the Library."""
    db.delete(own_playlist(db, member, playlist_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{playlist_id}/add")
def add_songs(
    playlist_id: int, body: AddSongs, member: CurrentMember, db: Db
) -> PlaylistOut:
    """Add songs above an entry, or at the end. Collection songs not yet in
    the Library are added to it."""
    playlist = own_playlist(db, member, playlist_id)
    add_songs_to(db, member, playlist, body.track_ids, body.before)
    db.commit()
    return _out(db, member, playlist)


@router.post("/{playlist_id}/remove")
def remove_entries(
    playlist_id: int, body: Entries, member: CurrentMember, db: Db
) -> PlaylistOut:
    """Take entries out of the Playlist. The songs stay in the Library."""
    playlist = own_playlist(db, member, playlist_id)
    remove_entries_from(db, playlist, body.entry_ids)
    db.commit()
    return _out(db, member, playlist)


@router.post("/{playlist_id}/move")
def move_entries(
    playlist_id: int, body: Move, member: CurrentMember, db: Db
) -> PlaylistOut:
    """Move entries, keeping their order, above another entry or to the end."""
    playlist = own_playlist(db, member, playlist_id)
    entries = playlist_entries(db, playlist)
    _check_in(
        entries, [*body.entry_ids, *([] if body.before is None else [body.before])]
    )
    moving = set(body.entry_ids)
    _place(entries, [e for e in entries if e.id in moving], body.before)
    playlist.changed_at = utcnow()
    db.commit()
    return _out(db, member, playlist)
