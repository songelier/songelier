"""The Collection: every Track the household has, for any Member to browse by
song, Album or artist, and to fix the shared metadata of (ADR-0003)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, UploadFile, status
from pydantic import BaseModel

from songelier.api.auth import CurrentMember, current_member, require_admin
from songelier.api.browse import add_browse_routes
from songelier.api.uploads import MAX_COVER_UPLOAD, UploadRoute, cover_bytes
from songelier.deps import Db, StorageDep, WorkerDep
from songelier.errors import Refused
from songelier.jobs import JobOut, job_out
from songelier.music import collection
from songelier.music.collection import DeletionPreview
from songelier.music.tags import TagEdit, TaggedTrack, editable_tags, start_set_artwork
from songelier.music.track_lists import SongIds
from songelier.music.tracks import collection_tracks, delete_tracks

router = APIRouter(prefix="/api/collection", dependencies=[Depends(current_member)])
add_browse_routes(router, library_only=False)
# Routes that take files.
uploads = APIRouter(
    prefix="/api/collection",
    dependencies=[Depends(current_member)],
    route_class=UploadRoute,
)


class TrackIds(BaseModel):
    ids: SongIds


class TaggedTracks(BaseModel):
    tracks: list[TaggedTrack]


@router.post("/tags")
def tags(body: TrackIds, db: Db) -> TaggedTracks:
    """Every editable tag of the Tracks asked for, for the editor."""
    return TaggedTracks(
        tracks=[
            TaggedTrack(**editable_tags(t)) for t in collection_tracks(db, body.ids)
        ]
    )


@router.post("/edit", status_code=status.HTTP_202_ACCEPTED)
def edit(
    body: TagEdit,
    member: CurrentMember,
    db: Db,
    worker: WorkerDep,
) -> JobOut:
    """Fix the shared metadata of Collection Tracks, for every Member: one,
    or several at once (such as a whole Album). Any Member may. A job
    rewrites the files' tags and moves them to where the new tags put them."""
    return job_out(
        collection.start_edit(db, worker, member, body.track_ids, body.changes)
    )


@uploads.post(
    "/artwork",
    status_code=status.HTTP_202_ACCEPTED,
    max_body_size=MAX_COVER_UPLOAD,
)
def set_artwork(
    # Starlette reads at most 1,000 fields of a form, so at most 1,000 songs.
    track_ids: Annotated[list[int], Form()],
    image: UploadFile,
    member: CurrentMember,
    db: Db,
    storage: StorageDep,
    worker: WorkerDep,
) -> JobOut:
    """Make a JPEG or PNG the cover of Collection Tracks, such as a whole
    Album, in their files, for every Member."""
    tracks = collection_tracks(db, track_ids)
    return job_out(
        start_set_artwork(
            db, worker, storage, member.id, tracks, cover_bytes(image), inbox=False
        )
    )


# Deleting songs from the Collection: Admins only, after a preview.
deleting = require_admin("Only Admins can delete songs from the Collection.")


class Deletion(BaseModel):
    track_ids: SongIds
    confirm: bool = False


@router.post("/delete/preview", dependencies=[Depends(deleting)])
def preview_deletion(body: Deletion, db: Db) -> DeletionPreview:
    """Whose Libraries, and how many of their Playlists, hold the songs."""
    return collection.deletion_preview(db, body.track_ids)


@router.post("/delete", dependencies=[Depends(deleting)])
def delete_songs(body: Deletion, db: Db, storage: StorageDep) -> dict[str, int]:
    """Delete songs from the Collection, for everyone."""
    if not body.confirm:
        raise Refused("Confirm the deletion first.")
    tracks = collection_tracks(db, body.track_ids)
    delete_tracks(db, storage, tracks)
    return {"deleted": len(tracks)}
