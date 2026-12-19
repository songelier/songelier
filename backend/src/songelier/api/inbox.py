"""Importing songs, and the Inbox they land in."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile, status

from songelier.api.auth import CurrentMember, current_member
from songelier.api.library import TrackSelection
from songelier.api.uploads import MAX_COVER_UPLOAD, UploadRoute, cover_bytes
from songelier.deps import Db, StorageDep, WorkerDep
from songelier.jobs import JobOut, job_out
from songelier.music import inbox
from songelier.music.imports import SentFile, start_import
from songelier.music.inbox import Inbox
from songelier.music.tags import TagEdit, start_set_artwork

router = APIRouter(prefix="/api/inbox", dependencies=[Depends(current_member)])
# Routes that take files. Importing may send much more than the others
# (`Settings.max_import_bytes`), so its limit is set in app.py.
uploads = APIRouter(
    prefix="/api/inbox",
    dependencies=[Depends(current_member)],
    route_class=UploadRoute,
)


@uploads.post("", status_code=status.HTTP_202_ACCEPTED)
def import_files(
    files: Annotated[list[UploadFile], File()],
    member: CurrentMember,
    db: Db,
    storage: StorageDep,
    worker: WorkerDep,
) -> JobOut:
    """Start an Import of uploaded files (audio, cover images, zips) into the
    Member's Inbox. The files are saved here; an Import job does the rest."""
    sent = [SentFile(f.filename or "upload", f.size or 0, f.file) for f in files]
    return job_out(start_import(db, worker, storage, member, sent))


@router.get("")
def get_inbox(member: CurrentMember, db: Db) -> Inbox:
    """The Member's Inbox, grouped by Album, with warnings about likely junk.
    An Album held back by a Migration isn't mixed with one Imported."""
    return inbox.inbox_of(db, member)


@router.post("/discard")
def discard(
    body: TrackSelection, member: CurrentMember, db: Db, storage: StorageDep
) -> dict[str, int]:
    """Throw Tracks in the Inbox away, files and all."""
    return {"discarded": inbox.discard(db, storage, member, body.track_ids)}


@router.post("/add-to-collection", status_code=status.HTTP_202_ACCEPTED)
def add_to_collection(
    body: TrackSelection, member: CurrentMember, db: Db, worker: WorkerDep
) -> JobOut:
    """Add Inbox Tracks to the Collection and the Member's Library. A job
    moves the files. Jobs run one at a time in order, so tag edits made
    before this are saved first."""
    return job_out(inbox.start_adding(db, worker, member, body.track_ids))


@router.post("/edit", status_code=status.HTTP_202_ACCEPTED)
def edit_tags(
    body: TagEdit, member: CurrentMember, db: Db, worker: WorkerDep
) -> JobOut:
    """Fix the tags of Inbox Tracks: one, or several at once (such as a
    whole Album). A job writes them into the files."""
    return job_out(inbox.start_edit(db, worker, member, body.track_ids, body.changes))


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
    """Make a JPEG or PNG the cover of Inbox Tracks, in their files."""
    tracks = inbox.chosen_tracks(db, member, track_ids)
    return job_out(
        start_set_artwork(
            db, worker, storage, member.id, tracks, cover_bytes(image), inbox=True
        )
    )
