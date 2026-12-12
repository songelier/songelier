"""Editing tags: what a Member may change on a Track, and writing it into the
Track's file. Shared by the Inbox (ticket 22) and the Collection (ticket 15).
"""

import dataclasses
import shutil
import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from songelier.jobs import JobContext, Worker, handles
from songelier.models import Job, Track
from songelier.storage import (
    Storage,
    TrackMetadata,
    embed_artwork,
    read_metadata,
    write_tags,
)

Text = Annotated[str, Field(max_length=500)]
Number = Annotated[int, Field(ge=1, le=999)]
TEXT_FIELDS = ("title", "artist", "album", "album_artist", "genre")


class TagChanges(BaseModel):
    """The tags to change; fields left out stay as they are on each Track.
    An empty text or a null number removes the tag."""

    model_config = ConfigDict(extra="forbid")

    title: Text | None = None
    artist: Text | None = None
    album: Text | None = None
    album_artist: Text | None = None
    genre: Text | None = None
    year: Annotated[int, Field(ge=1000, le=9999)] | None = None
    track_number: Number | None = None
    track_count: Number | None = None
    disc_number: Number | None = None
    disc_count: Number | None = None
    compilation: bool | None = None

    def given(self) -> dict[str, Any]:
        """The fields sent, with a null text meaning an empty one."""
        changes = self.model_dump(include=self.model_fields_set)
        return {
            k: ("" if k in TEXT_FIELDS and v is None else v) for k, v in changes.items()
        }


class TagEdit(BaseModel):
    track_ids: list[int]
    changes: TagChanges


class TaggedTrack(BaseModel):
    """A Track with every tag a Member can edit, for the editor."""

    id: int
    title: str
    artist: str
    album: str
    album_artist: str
    genre: str
    year: int | None
    track_number: int | None
    track_count: int | None
    disc_number: int | None
    disc_count: int | None
    compilation: bool
    has_artwork: bool


def metadata_of(track: Track) -> TrackMetadata:
    return TrackMetadata(
        **{f.name: getattr(track, f.name) for f in dataclasses.fields(TrackMetadata)}
    )


def retag(path: Path, track: Track, changes: dict[str, Any]) -> None:
    """Write the changes into the Track's file, then read the file back, so
    the database shows what the file says."""
    wanted = dataclasses.replace(metadata_of(track), **changes)
    write_tags(path, wanted, set(changes))
    written = read_metadata(path)
    if written is None:
        raise RuntimeError(f"Couldn't read {track.source_name} back.")
    for field in dataclasses.fields(TrackMetadata):
        setattr(track, field.name, getattr(written, field.name))
    track.album_key = written.album_key


MAX_IMAGE_BYTES = 20 * 1024 * 1024


def image_type(data: bytes) -> str | None:
    """The media type of a JPEG or PNG image, by its first bytes."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def start_set_artwork(
    db: Session,
    worker: Worker,
    storage: Storage,
    member_id: int,
    tracks: list[Track],
    image: UploadFile,
    *,
    inbox: bool,
) -> Job:
    """Check the image and start a job embedding it into the Tracks' files."""
    data = image.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "The image is too big: 20 MB at most."
        )
    mime = image_type(data)
    if mime is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose a JPEG or PNG image.")
    staging = uuid.uuid4().hex
    folder = storage.staging(staging)
    folder.mkdir(parents=True)
    (folder / "cover").write_bytes(data)
    payload = {
        "track_ids": [t.id for t in tracks],
        "staging": staging,
        "mime": mime,
        "inbox": inbox,
    }
    return worker.submit(db, "set_artwork", payload, member_id=member_id)


@handles("set_artwork")
def run_set_artwork(context: JobContext) -> None:
    """Embed the image into each file as its front cover. Tracks that moved
    between the Inbox and the Collection meanwhile are left alone."""
    job, db, storage = context.job, context.db, context.storage
    ids: list[int] = job.payload["track_ids"]
    inbox: bool = job.payload["inbox"]
    folder = storage.staging(job.payload["staging"])
    data = (folder / "cover").read_bytes()
    result: dict[str, Any] = dict(job.result or {"edited": 0})
    for n, track_id in enumerate(ids[job.done :], start=job.done + 1):
        track = db.get(Track, track_id)
        where = storage.inbox_file if inbox else storage.music_file
        owned = not inbox or (
            track is not None and track.imported_by_id == job.member_id
        )
        if track is not None and track.in_inbox == inbox and owned:
            embed_artwork(where(track.path), data, job.payload["mime"])
            track.has_artwork = True
            result["edited"] += 1
        context.progress(n, len(ids), result)
    shutil.rmtree(folder)
