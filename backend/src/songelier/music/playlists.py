"""A Member's own Playlists: ordered lists of songs from their Library, in
which the same song may appear more than once. Nobody else sees them.

Adding a Collection song to a Playlist adds it to the Library too. Removing
it from the Library removes it from the Playlists: each entry points at the
Library entry, and the database cascades (see PlaylistEntry).

The web app and phone apps make their changes here alike, and each change notes
when the Playlist changed.
"""

from collections.abc import Mapping
from typing import NamedTuple

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from songelier.errors import NotFound, Refused
from songelier.music.library import add_to_library
from songelier.music.track_lists import TrackRow, tracks_by_id
from songelier.storage.models import (
    Member,
    Playlist,
    PlaylistEntry,
    PlaylistGap,
    Track,
    utcnow,
)

LONGEST_NAME = 200
# The most songs a Playlist holds, so it stays quick to open and to change. One
# brought in by a Migration may hold more, but grows no further.
LONGEST_PLAYLIST = 10_000


def own_playlist(db: Session, member: Member, playlist_id: int) -> Playlist:
    """One of the Member's own Playlists; NotFound for anyone else's."""
    playlist = db.get(Playlist, playlist_id)
    if playlist is None or playlist.member_id != member.id:
        raise NotFound("No such Playlist.")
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
        raise Refused("Not in this Playlist.")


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
    room = LONGEST_PLAYLIST - len(entries)
    if len(track_ids) > room:
        left = f"room for {room:,} more" if room > 0 else "no room for more"
        raise Refused(
            f"A Playlist holds at most {LONGEST_PLAYLIST:,} songs, "
            f"and this one has {left}."
        )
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


def move_entries_in(
    db: Session, playlist: Playlist, entry_ids: list[int], before: int | None
) -> None:
    """Move entries, keeping their order, above another entry or to the end.
    Not committed."""
    entries = playlist_entries(db, playlist)
    _check_in(entries, [*entry_ids, *([] if before is None else [before])])
    moving = set(entry_ids)
    _place(entries, [e for e in entries if e.id in moving], before)
    playlist.changed_at = utcnow()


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
    library file, or if none is left of those, right before the next one."""
    known = [(e.place, n) for n, e in enumerate(entries) if e.place is not None]
    above = [k for k in known if k[0] < place]
    if above:
        return max(above)[1] + 1
    return min(known)[1] if known else len(entries)
