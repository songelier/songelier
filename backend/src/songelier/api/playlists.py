"""The logged-in Member's own Playlists."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, StringConstraints
from sqlalchemy.orm import Session

from songelier.api.auth import CurrentMember, current_member
from songelier.deps import Db
from songelier.music.playlists import (
    LONGEST_NAME,
    add_songs_to,
    move_entries_in,
    new_playlist,
    own_playlist,
    own_playlists,
    playlist_songs,
    remove_entries_from,
    rename,
)
from songelier.music.track_lists import SongIds, TrackRow
from songelier.storage.models import Member, Playlist

router = APIRouter(prefix="/api/playlists", dependencies=[Depends(current_member)])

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
    track_ids: SongIds = []


class Rename(BaseModel):
    name: Name


class AddSongs(BaseModel):
    track_ids: SongIds
    before: int | None = None  # an entry id; None adds at the end


class Entries(BaseModel):
    entry_ids: SongIds


class Move(BaseModel):
    entry_ids: SongIds
    before: int | None = None  # an entry id; None moves to the end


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
    move_entries_in(db, playlist, body.entry_ids, body.before)
    db.commit()
    return _out(db, member, playlist)
