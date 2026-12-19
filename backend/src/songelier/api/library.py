"""The logged-in Member's Library: browsing it (see browse.py), adding and
removing Tracks, rating them and counting plays."""

from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from songelier.api.auth import CurrentMember, current_member
from songelier.api.browse import add_browse_routes
from songelier.deps import Db
from songelier.errors import NotFound
from songelier.music import library
from songelier.music.track_lists import Mark, SongIds
from songelier.storage.models import utcnow

router = APIRouter(prefix="/api/library", dependencies=[Depends(current_member)])
add_browse_routes(router, library_only=True)


class TrackSelection(BaseModel):
    track_ids: SongIds


@router.post("/add")
def add(body: TrackSelection, member: CurrentMember, db: Db) -> dict[str, int]:
    """Add Collection Tracks to the Member's Library. Tracks already there
    are left as they are."""
    added = library.add_to_library(db, member, body.track_ids)
    db.commit()
    return {"added": added}


@router.post("/remove")
def remove_from_library(
    body: TrackSelection, member: CurrentMember, db: Db
) -> dict[str, int]:
    """Remove Tracks from the Member's Library, and so from the Member's
    Playlists (the database cascades). They stay in the Collection."""
    removed = library.remove_from_library(db, member, body.track_ids)
    db.commit()
    return {"removed": removed}


class PlayCount(BaseModel):
    plays: int
    last_played: datetime


@router.post("/{track_id}/plays")
def count_play(track_id: int, member: CurrentMember, db: Db) -> PlayCount:
    """Count a play to the end. Only Tracks in the Member's own Library keep
    statistics; plays from the Collection of anything else are not counted."""
    entry = library.record_play(db, member, track_id, utcnow())
    if entry is None or entry.last_played is None:
        raise NotFound("Not in your Library.")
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
    entry = library.own_entry(db, member, track_id)
    if entry is None:
        raise NotFound("Not in your Library.")
    if "rating" in body.model_fields_set and body.rating is not None:
        entry.rating = body.rating
    if "mark" in body.model_fields_set:
        entry.mark = body.mark
    db.commit()
    return OwnData(rating=entry.rating, mark=Mark(entry.mark) if entry.mark else None)
