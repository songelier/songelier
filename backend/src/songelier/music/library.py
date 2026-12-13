"""A Member's Library: adding and removing Tracks, rating them and counting
plays. Lists of its songs are in `track_lists.py`.

Adding and removing only ever touch this Member's Library entries; the
Collection and other Members' Libraries are never affected. All of this is the same
for the web app and phone apps.
"""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from songelier.music.tracks import collection_ids, collection_track
from songelier.storage.models import LibraryEntry, Member


def add_to_library(db: Session, member: Member, track_ids: Iterable[int]) -> int:
    """Add Collection Tracks to the Member's Library, leaving those already
    there as they are; how many were added. Not committed. Raises NotFound if
    any id is not a Collection Track."""
    wanted = collection_ids(db, track_ids)
    already = set(
        db.scalars(
            select(LibraryEntry.track_id).where(
                LibraryEntry.member_id == member.id, LibraryEntry.track_id.in_(wanted)
            )
        )
    )
    for track_id in sorted(wanted - already):
        db.add(LibraryEntry(member_id=member.id, track_id=track_id))
    db.flush()
    return len(wanted - already)


def remove_from_library(db: Session, member: Member, track_ids: list[int]) -> int:
    """Remove Tracks from the Member's Library, and so from the Member's
    Playlists (the database cascades); how many. They stay in the Collection.
    Not committed."""
    result = db.execute(
        delete(LibraryEntry).where(
            LibraryEntry.member_id == member.id, LibraryEntry.track_id.in_(track_ids)
        )
    )
    return result.rowcount  # type: ignore[attr-defined]


def own_entry(
    db: Session, member: Member, track_id: int, *, add: bool = False
) -> LibraryEntry | None:
    """The Member's Library entry for a Track, which holds their rating, mark
    and plays. With `add`, a Collection Track not yet in their Library is
    added first, as phone apps do when a song is rated or loved. None for a
    Track not in their Library (or not in the Collection). Not committed."""
    entry = db.get(LibraryEntry, (member.id, track_id))
    if entry is None and add and collection_track(db, track_id) is not None:
        add_to_library(db, member, [track_id])
        entry = db.get(LibraryEntry, (member.id, track_id))
    return entry


def record_play(
    db: Session, member: Member, track_id: int, at: datetime
) -> LibraryEntry | None:
    """Count a play to the end, made at `at`: earlier for a play a phone made
    offline. Only Tracks in the Member's own Library keep statistics; None
    for anything else. Not committed."""
    entry = db.get(LibraryEntry, (member.id, track_id))
    if entry is None:
        return None
    entry.plays += 1
    if entry.last_played is None or at > entry.last_played:
        entry.last_played = at
    return entry
