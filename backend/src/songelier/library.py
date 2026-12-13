"""The logged-in Member's Library: browsing it (see browse.py), adding and
removing Tracks, rating them and counting plays.

Adding and removing only ever touch this Member's Library entries; the
Collection and other Members' Libraries are never affected. Ratings, marks and
plays are set here for the web app and phone apps alike (`subsonic.library`).
"""

from collections.abc import Iterable
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member
from songelier.browse import add_browse_routes
from songelier.deps import Db
from songelier.errors import NotFound
from songelier.models import LibraryEntry, Member, Track, utcnow
from songelier.track_lists import Mark
from songelier.tracks import collection_track

router = APIRouter(prefix="/api/library", dependencies=[Depends(current_member)])
add_browse_routes(router, library_only=True)


class TrackSelection(BaseModel):
    track_ids: list[int]


def add_to_library(db: Session, member: Member, track_ids: Iterable[int]) -> int:
    """Add Collection Tracks to the Member's Library, leaving those already
    there as they are; how many were added. Not committed. Raises NotFound if
    any id is not a Collection Track."""
    wanted = set(track_ids)
    found = set(
        db.scalars(
            select(Track.id).where(Track.id.in_(wanted), Track.in_inbox.is_(False))
        )
    )
    if found != wanted:
        raise NotFound("Not in the Collection.")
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


@router.post("/add")
def add(body: TrackSelection, member: CurrentMember, db: Db) -> dict[str, int]:
    """Add Collection Tracks to the Member's Library. Tracks already there
    are left as they are."""
    added = add_to_library(db, member, body.track_ids)
    db.commit()
    return {"added": added}


@router.post("/remove")
def remove_from_library(
    body: TrackSelection, member: CurrentMember, db: Db
) -> dict[str, int]:
    """Remove Tracks from the Member's Library, and so from the Member's
    Playlists (the database cascades). They stay in the Collection."""
    result = db.execute(
        delete(LibraryEntry).where(
            LibraryEntry.member_id == member.id,
            LibraryEntry.track_id.in_(body.track_ids),
        )
    )
    db.commit()
    return {"removed": result.rowcount}  # type: ignore[attr-defined]


class PlayCount(BaseModel):
    plays: int
    last_played: datetime


@router.post("/{track_id}/plays")
def count_play(track_id: int, member: CurrentMember, db: Db) -> PlayCount:
    """Count a play to the end. Only Tracks in the Member's own Library keep
    statistics; plays from the Collection of anything else are not counted."""
    entry = record_play(db, member, track_id, utcnow())
    if entry is None or entry.last_played is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not in your Library.")
    db.commit()
    return PlayCount(plays=entry.plays, last_played=entry.last_played)


class OwnData(BaseModel):
    """The Member's own rating and mark for a Track."""

    rating: int = Field(ge=0, le=5)
    mark: Mark | None


class OwnDataChange(BaseModel):
    """Only the fields sent are changed; send "mark": null to clear it."""

    rating: int | None = Field(default=None, ge=0, le=5)
    mark: Mark | None = None


@router.patch("/{track_id}")
def set_own_data(
    track_id: int, body: OwnDataChange, member: CurrentMember, db: Db
) -> OwnData:
    """Rate a song in the Member's Library, or mark it loved or disliked.
    Ratings and marks are the Member's alone."""
    entry = own_entry(db, member, track_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not in your Library.")
    if "rating" in body.model_fields_set and body.rating is not None:
        entry.rating = body.rating
    if "mark" in body.model_fields_set:
        entry.mark = body.mark
    db.commit()
    return OwnData(rating=entry.rating, mark=Mark(entry.mark) if entry.mark else None)
