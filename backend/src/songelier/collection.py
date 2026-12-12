"""The Collection: every Track the family has, for any Member to browse by
song, Album or artist, and to fix the shared metadata of (ADR-0003)."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member, require_admin
from songelier.browse import add_browse_routes
from songelier.deps import Db, StorageDep
from songelier.jobs import JobContext, JobOut, WorkerDep, handles, job_out
from songelier.models import LibraryEntry, Member, PlaylistEntry, Track
from songelier.storage import Storage
from songelier.tags import (
    TagEdit,
    TaggedTrack,
    editable_tags,
    metadata_of,
    retag,
    start_set_artwork,
)
from songelier.tracks import collection_tracks, delete_tracks
from songelier.uploads import MAX_COVER_UPLOAD, UploadRoute

router = APIRouter(prefix="/api/collection", dependencies=[Depends(current_member)])
add_browse_routes(router, library_only=False)
# Routes that take files.
uploads = APIRouter(
    prefix="/api/collection",
    dependencies=[Depends(current_member)],
    route_class=UploadRoute,
)


class TrackIds(BaseModel):
    ids: list[int]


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
    changes = body.changes.given()
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nothing to change.")
    tracks = collection_tracks(db, body.track_ids)
    payload = {"track_ids": [t.id for t in tracks], "changes": changes}
    return job_out(worker.submit(db, "edit_collection", payload, member_id=member.id))


@uploads.post(
    "/artwork",
    status_code=status.HTTP_202_ACCEPTED,
    max_body_size=MAX_COVER_UPLOAD,
)
def set_artwork(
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
        start_set_artwork(db, worker, storage, member.id, tracks, image, inbox=False)
    )


@handles("edit_collection")
def run_edit(context: JobContext) -> None:
    """Rewrite each file's tags, then move it to its new canonical path.

    A move is saved in the job before it happens and cleared once the Track's
    new path is saved, so a move cut off by a restart is finished then: the
    database and the music folder never disagree about where a file is.
    """
    job, db, storage = context.job, context.db, context.storage
    ids: list[int] = job.payload["track_ids"]
    changes: dict[str, Any] = job.payload["changes"]
    result: dict[str, Any] = dict(job.result or {"edited": 0})
    moving = result.pop("moving", None)
    if moving:
        _finish_move(db, storage, moving)
        context.progress(job.done, len(ids), result)

    for n, track_id in enumerate(ids[job.done :], start=job.done + 1):
        track = db.get(Track, track_id)
        if track is not None and not track.in_inbox:
            retag(storage.music_file(track.path), track, changes)
            fallback = Path(track.source_name).stem
            target = storage.path_for(track.path, metadata_of(track), fallback)
            if target != track.path:
                move = {"id": track.id, "from": track.path, "to": target}
                context.progress(n - 1, len(ids), {**result, "moving": move})
                storage.move_in_music_folder(track.path, target)
                track.path = target
            result["edited"] += 1
        context.progress(n, len(ids), result)


def _finish_move(db: Session, storage: Storage, moving: dict[str, Any]) -> None:
    """Finish a move the app was in the middle of when it stopped."""
    source, target = moving["from"], moving["to"]
    if storage.music_file(source).exists() and not storage.music_file(target).exists():
        storage.move_in_music_folder(source, target)
    track = db.get(Track, moving["id"])
    if track is not None and storage.music_file(target).exists():
        track.path = target


# Deleting songs from the Collection: Admins only, after a preview.
deleting = require_admin("Only Admins can delete songs from the Collection.")


class Deletion(BaseModel):
    track_ids: list[int]
    confirm: bool = False


class Holder(BaseModel):
    """A Member whose Library holds some of the songs."""

    username: str
    songs: int
    playlists: int  # of theirs, holding any of the songs


class DeletionPreview(BaseModel):
    songs: int
    members: list[Holder]


@router.post("/delete/preview", dependencies=[Depends(deleting)])
def preview_deletion(body: Deletion, db: Db) -> DeletionPreview:
    """Whose Libraries, and how many of their Playlists, hold the songs."""
    tracks = collection_tracks(db, body.track_ids)
    ids = [t.id for t in tracks]
    songs: dict[str, int] = {
        name: count
        for name, count in db.execute(
            select(Member.username, func.count())
            .join(LibraryEntry, LibraryEntry.member_id == Member.id)
            .where(LibraryEntry.track_id.in_(ids))
            .group_by(Member.id)
        )
    }
    playlists: dict[str, int] = {
        name: count
        for name, count in db.execute(
            select(
                Member.username, func.count(func.distinct(PlaylistEntry.playlist_id))
            )
            .join(PlaylistEntry, PlaylistEntry.member_id == Member.id)
            .where(PlaylistEntry.track_id.in_(ids))
            .group_by(Member.id)
        )
    }
    return DeletionPreview(
        songs=len(tracks),
        members=[
            Holder(username=name, songs=count, playlists=playlists.get(name, 0))
            for name, count in sorted(songs.items(), key=lambda s: s[0].lower())
        ],
    )


@router.post("/delete", dependencies=[Depends(deleting)])
def delete_songs(body: Deletion, db: Db, storage: StorageDep) -> dict[str, int]:
    """Delete songs from the Collection, for everyone."""
    if not body.confirm:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Confirm the deletion first.")
    tracks = collection_tracks(db, body.track_ids)
    delete_tracks(db, storage, tracks)
    return {"deleted": len(tracks)}
