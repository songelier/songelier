"""The Collection: every Track the household has. Any Member may fix its shared
metadata (ADR-0003), which moves the files to where the new tags put them. Lists of its
songs are in `track_lists.py`."""

from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from songelier.jobs import JobContext, Worker, handles
from songelier.music.tags import TagChanges, retag
from songelier.music.tracks import collection_ids, collection_tracks, metadata_of
from songelier.storage.files import Storage
from songelier.storage.models import Job, LibraryEntry, Member, PlaylistEntry, Track


def start_edit(
    db: Session, worker: Worker, member: Member, ids: list[int], changes: TagChanges
) -> Job:
    """Fix the shared metadata of Collection Tracks, for every Member. A job
    does the work."""
    given = changes.given()
    tracks = collection_tracks(db, ids)
    payload = {"track_ids": [t.id for t in tracks], "changes": given}
    return worker.submit(db, "edit_collection", payload, member_id=member.id)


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


class Holder(BaseModel):
    """A Member whose Library holds some of the songs."""

    username: str
    songs: int
    playlists: int  # of theirs, holding any of the songs


class DeletionPreview(BaseModel):
    songs: int
    members: list[Holder]


def deletion_preview(db: Session, ids: list[int]) -> DeletionPreview:
    """Whose Libraries, and how many of their Playlists, hold the songs."""
    found = collection_ids(db, ids)
    songs: dict[str, int] = {
        name: count
        for name, count in db.execute(
            select(Member.username, func.count())
            .join(LibraryEntry, LibraryEntry.member_id == Member.id)
            .where(LibraryEntry.track_id.in_(found))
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
            .where(PlaylistEntry.track_id.in_(found))
            .group_by(Member.id)
        )
    }
    return DeletionPreview(
        songs=len(found),
        members=[
            Holder(username=name, songs=count, playlists=playlists.get(name, 0))
            for name, count in sorted(songs.items(), key=lambda s: s[0].lower())
        ],
    )
