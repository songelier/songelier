"""The playlists of an iTunes or Music library, which become the Member's own
Playlists at the end of a Migration.

Not all of their songs need to be there by then: some wait in the Admin's
Inbox, and some may come with a later Migration of the same library. Their
places are kept as gaps, and each song takes its own when it comes, whatever the
Member has done to the Playlist meanwhile.
"""

from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from songelier.itunes_library import described, song_id
from songelier.models import (
    LibraryEntry,
    Migration,
    MigrationAlbum,
    MigrationMatch,
    MigrationSong,
    Playlist,
    PlaylistEntry,
    PlaylistGap,
    Track,
    utcnow,
)
from songelier.playlists import playlist_entries

LONGEST_NAME = 200  # as for those made here (playlists.Name)


class MissingSong(BaseModel):
    song: str
    inbox_track_id: int | None  # the song in the Inbox that is to come, if any


class BroughtPlaylist(BaseModel):
    """What came of a playlist in the library file."""

    name: str
    made: bool  # not when none of its songs came along
    songs: int
    missing: list[MissingSong]


def own_lists(library: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The playlists that come along: those the person filled by hand."""
    return [p for p in library["playlists"] if p["songs"] and not p["smart"]]


def bring_playlists(db: Session, migration: Migration) -> list[BroughtPlaylist]:
    """Make the Member's Playlists of those in the library file. One that came
    with an earlier Migration isn't made again: it only gets the songs that
    were missing. Not committed."""
    member_id, library = migration.member_id, migration.library
    if member_id is None or not library:
        return []
    here, waiting = _arrived(db, migration)
    songs = {s["Track ID"]: s for s in library["songs"]}
    there = {
        p.library_id: p
        for p in db.scalars(
            select(Playlist).where(
                Playlist.member_id == member_id, Playlist.library_id.is_not(None)
            )
        )
    }
    brought = []
    for wanted in own_lists(library):
        items = [songs[n] for n in wanted["songs"] if n in songs]
        ids = [song_id(song) for song in items]
        name = wanted["name"].strip()[:LONGEST_NAME] or "Untitled playlist"
        library_id = wanted["id"] or name
        playlist = there.get(library_id)
        if playlist is not None:
            fill_gaps(db, member_id, here, playlist)
        elif here.keys() & ids or waiting.keys() & ids:
            playlist = Playlist(member_id=member_id, name=name, library_id=library_id)
            _fill_new(db, playlist, ids, here)
        if playlist is None:
            missing = ids
        else:
            missing = db.scalars(
                select(PlaylistGap.song)
                .where(PlaylistGap.playlist_id == playlist.id)
                .order_by(PlaylistGap.place)
            ).all()
        names = {song_id(song): described(song) for song in items}
        brought.append(
            BroughtPlaylist(
                name=playlist.name if playlist else name,
                made=playlist is not None,
                songs=len(playlist_entries(db, playlist)) if playlist else 0,
                missing=[
                    MissingSong(song=names[i], inbox_track_id=waiting.get(i))
                    for i in missing
                    if i in names
                ],
            )
        )
    return brought


def _arrived(
    db: Session, migration: Migration
) -> tuple[dict[str, int], dict[str, int]]:
    """The Tracks this Migration brought or found, by the songs' ids in the
    library file: those in the Member's Library, and those that will go there from
    the Inbox."""
    held_back = aliased(Migration)
    columns = (Track.id, Track.in_inbox, held_back.member_id, LibraryEntry.track_id)
    brought = (
        select(MigrationSong.history, *columns)
        .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
        .join(Track, Track.id == MigrationSong.track_id)
        .where(MigrationAlbum.migration_id == migration.id)
    )
    found = (
        select(MigrationMatch.history, *columns)
        .join(Track, Track.id == MigrationMatch.track_id)
        .where(MigrationMatch.migration_id == migration.id)
    )
    here: dict[str, int] = {}
    waiting: dict[str, int] = {}
    for songs in (brought, found):
        rows = db.execute(
            songs.outerjoin(held_back, held_back.id == Track.migration_id).outerjoin(
                LibraryEntry,
                (LibraryEntry.track_id == Track.id)
                & (LibraryEntry.member_id == migration.member_id),
            )
        )
        for history, track_id, in_inbox, for_member, entry in rows:
            for song in history.get("songs", []):
                if entry:
                    here[song] = track_id
                elif in_inbox and for_member == migration.member_id:
                    waiting[song] = track_id
    return here, waiting


def _fill_new(
    db: Session, playlist: Playlist, ids: list[str], here: Mapping[str, int]
) -> None:
    db.add(playlist)
    db.flush()
    position = 0
    for place, song in enumerate(ids):
        if song in here:
            db.add(
                PlaylistEntry(
                    playlist_id=playlist.id,
                    member_id=playlist.member_id,
                    track_id=here[song],
                    position=position,
                    place=place,
                )
            )
            position += 1
        else:
            db.add(PlaylistGap(playlist_id=playlist.id, place=place, song=song))
    db.flush()


def fill_gaps(
    db: Session,
    member_id: int,
    tracks: Mapping[str, int],
    playlist: Playlist | None = None,
) -> None:
    """Put songs that have come into the Member's Library in the places kept for
    them, in one Playlist or all of the Member's. `tracks` are their ids by those
    in the library file. Not committed."""
    gaps = (
        select(PlaylistGap, Playlist)
        .join(Playlist, Playlist.id == PlaylistGap.playlist_id)
        .where(Playlist.member_id == member_id)
        .order_by(PlaylistGap.playlist_id, PlaylistGap.place)
    )
    if playlist is not None:
        gaps = gaps.where(Playlist.id == playlist.id)
    else:
        gaps = gaps.where(PlaylistGap.song.in_(tracks))
    for gap, filled in db.execute(gaps).all():
        if gap.song not in tracks:
            continue
        entries = playlist_entries(db, filled)
        entry = PlaylistEntry(
            playlist_id=filled.id,
            member_id=member_id,
            track_id=tracks[gap.song],
            position=0,
            place=gap.place,
        )
        db.add(entry)
        entries.insert(_index(entries, gap.place), entry)
        for position, each in enumerate(entries):
            each.position = position
        db.delete(gap)
        db.flush()
        filled.changed_at = utcnow()


def _index(entries: list[PlaylistEntry], place: int) -> int:
    """Where a song belongs: right after the one that came before it in the
    library, or if none is left of those, right before the next one."""
    known = [(e.place, n) for n, e in enumerate(entries) if e.place is not None]
    above = [k for k in known if k[0] < place]
    if above:
        return max(above)[1] + 1
    return min(known)[1] if known else len(entries)


def inbox_tracks(db: Session, playlists: Iterable[BroughtPlaylist]) -> dict[int, bool]:
    """Of the songs that were waiting in the Inbox, those that are still in
    Songelier, and whether they wait there still."""
    ids = {m.inbox_track_id for p in playlists for m in p.missing if m.inbox_track_id}
    if not ids:
        return {}
    held_back = select(Track.id, Track.in_inbox).where(Track.migration_id.is_not(None))
    return {i: waits for i, waits in db.execute(held_back) if i in ids}
