"""Import: uploaded files land in the Member's private Inbox (ADR-0005).

From there the Member discards junk and adds the rest to the Collection,
which files it in the music folder and puts it in their Library. Nothing is
ever deduplicated (ADR-0001); the Inbox only warns.
"""

import dataclasses
import logging
import shutil
import uuid
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member
from songelier.deps import Db, StorageDep
from songelier.jobs import JobContext, JobOut, WorkerDep, handles, job_out
from songelier.listening_history import SongHistory, add_with_history
from songelier.migrated_playlists import fill_gaps
from songelier.models import Job, Member, Migration, Track, WaitingHistory, utcnow
from songelier.storage import (
    IMAGES,
    JUNK,
    OTHER_AUDIO,
    READABLE_AUDIO,
    Storage,
    TrackMetadata,
    UnpackError,
    embed_artwork,
    pick_cover,
    read_metadata,
    safe_file_name,
    unpack_zip,
)
from songelier.tag_warnings import (
    album_warnings,
    spelling_key,
    track_warnings,
)
from songelier.tags import (
    TagEdit,
    TaggedTrack,
    editable_tags,
    metadata_of,
    retag,
    start_set_artwork,
)
from songelier.tracks import delete_tracks
from songelier.uploads import MAX_COVER_UPLOAD, UploadRoute, require_room

log = logging.getLogger(__name__)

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
    staging = uuid.uuid4().hex
    loose = storage.staging(staging) / "files" / LOOSE
    zips = storage.staging(staging) / "zips"
    try:
        for n, upload in enumerate(files):
            name = safe_file_name(Path(upload.filename or "upload").name)
            if name.lower().endswith(".zip"):
                # Zips are unpacked by the job: a big one takes a while.
                target = zips / f"{n:04d}" / name
            else:
                target = _free_name(loose / name)
            require_room(storage.inbox_dir, upload.size or 0)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                shutil.copyfileobj(upload.file, out)
    except Exception:
        shutil.rmtree(storage.staging(staging), ignore_errors=True)
        raise
    job = worker.submit(db, "import", {"staging": staging}, member_id=member.id)
    return job_out(job)


# Loose files go in a folder of their own, so they can share a cover image
# that was uploaded with them. Zips are unpacked next to it, one per folder.
LOOSE = "loose"


def _free_name(path: Path) -> Path:
    """The path, or "name 2.ext" and so on if it is taken."""
    candidate, n = path, 1
    while candidate.exists():
        n += 1
        candidate = path.with_name(f"{path.stem} {n}{path.suffix}")
    return candidate


def _metadata(path: Path) -> TrackMetadata | None:
    """What an uploaded file says about itself; None when it can't be read,
    whatever is wrong with it."""
    try:
        return read_metadata(path)
    except Exception:
        log.exception("Reading an uploaded file failed")
        return None


def _import_song(
    db: Session,
    storage: Storage,
    member_id: int,
    path: Path,
    metadata: TrackMetadata,
    cover_for: Callable[[Path], tuple[bytes, str] | None],
) -> bool:
    """Put one song in the Inbox, not yet committed. False when something is
    wrong with it: the rest of the Import must go on without it."""
    inbox_path = None
    try:
        if not metadata.has_artwork and (cover := cover_for(path)) is not None:
            embed_artwork(path, *cover)
            metadata = dataclasses.replace(metadata, has_artwork=True)
        inbox_path = storage.move_to_inbox(member_id, path)
        db.add(
            Track(
                **dataclasses.asdict(metadata),
                album_key=metadata.album_key,
                path=inbox_path,
                source_name=path.name,
                in_inbox=True,
                imported_by_id=member_id,
            )
        )
        db.flush()
    except Exception:
        log.exception("Importing a song failed")
        db.rollback()
        if inbox_path is not None:
            storage.discard_from_inbox(inbox_path)
        return False
    return True


@handles("import")
def run_import(context: JobContext) -> None:
    """Unpack the zips, then Import each audio file into the Inbox, saving
    progress after each one. After a restart it carries on with the files
    still staged. Cover images found next to songs are embedded into those
    that have no artwork; other files are ignored. A file that can't be
    Imported is reported, and the rest go on."""
    job, db, storage = context.job, context.db, context.storage
    member_id = job.member_id
    assert member_id is not None
    staged = storage.staging(job.payload["staging"])
    files = staged / "files"
    result: dict[str, Any] = job.result or {"added": 0, "skipped": [], "ignored": []}

    left = storage.max_import_bytes
    for archive in sorted((staged / "zips").glob("*/*")):
        folder = files / archive.parent.name / archive.name
        # A restart can leave it half unpacked.
        shutil.rmtree(folder, ignore_errors=True)
        try:
            left -= unpack_zip(archive, folder, left)
        except UnpackError as error:
            result["skipped"].append({"name": archive.name, "reason": str(error)})
        shutil.rmtree(archive.parent)
        context.progress(0, 0, result)

    def shown(path: Path) -> str:
        """The name the Member knows a file by: inside its zip, or as is."""
        return path.relative_to(files).as_posix().split("/", 1)[1]

    everything = sorted(p for p in files.rglob("*") if p.is_file())
    audio = []
    for path in everything:
        suffix = path.suffix.lower()
        if path.name in JUNK or path.name.startswith("._"):
            continue
        if suffix in IMAGES:
            continue
        if suffix in READABLE_AUDIO or suffix in OTHER_AUDIO:
            audio.append(path)
        elif _metadata(path) is not None:
            audio.append(path)  # audio with an unusual name
        else:
            result["ignored"].append(shown(path))
            path.unlink()

    covers: dict[Path, tuple[bytes, str] | None] = {}

    def cover_for(path: Path) -> tuple[bytes, str] | None:
        if path.parent not in covers:
            images = [i for i in path.parent.iterdir() if i.suffix.lower() in IMAGES]
            covers[path.parent] = pick_cover(images)
        return covers[path.parent]

    for n, path in enumerate(audio, start=1):
        metadata = _metadata(path)
        if metadata and _import_song(db, storage, member_id, path, metadata, cover_for):
            result["added"] += 1
        else:
            if metadata:
                reason = "Something went wrong with this file."
            elif path.suffix.lower() in READABLE_AUDIO:
                reason = "Couldn't read this audio file. It may be damaged."
            else:
                reason = "This audio format isn't supported."
            result["skipped"].append({"name": shown(path), "reason": reason})
            path.unlink(missing_ok=True)
        context.progress(n, len(audio), result)

    result["skipped"].sort(key=lambda s: s["name"])
    result["ignored"].sort()
    context.progress(len(audio), len(audio), result)
    shutil.rmtree(staged)


class InboxTrack(TaggedTrack):
    seconds: float
    source_name: str
    warnings: list[str]


class InboxAlbum(BaseModel):
    album: str
    artist: str
    compilation: bool
    held_back: bool  # by a Migration
    for_member: str | None  # whose Library a held-back one goes into, if any
    warnings: list[str]
    tracks: list[InboxTrack]


class Inbox(BaseModel):
    count: int
    albums: list[InboxAlbum]


def _inbox_tracks(db: Session, member: Member) -> list[Track]:
    return list(
        db.scalars(
            select(Track).where(Track.in_inbox, Track.imported_by_id == member.id)
        )
    )


def album_importers(db: Session, key: str) -> list[str]:
    """Who brought an Album into the Collection already, if anyone."""
    names = db.execute(
        select(Member.username)
        .select_from(Track)
        .outerjoin(Member, Track.imported_by_id == Member.id)
        .where(Track.album_key == key, Track.in_inbox.is_(False))
        .distinct()
    ).scalars()
    return sorted({name or "a former Member" for name in names})


def collection_artists(db: Session) -> dict[str, str]:
    """The Collection's artists and album artists, by their spelling key."""
    rows = db.execute(
        select(Track.artist, Track.album_artist)
        .where(Track.in_inbox.is_(False))
        .distinct()
    )
    return {spelling_key(name): name for row in rows for name in row if name.strip()}


@router.get("")
def get_inbox(member: CurrentMember, db: Db) -> Inbox:
    """The Member's Inbox, grouped by Album, with warnings about likely junk.
    An Album held back by a Migration isn't mixed with one Imported."""
    tracks = _inbox_tracks(db, member)
    groups: dict[tuple[str, int | None], list[Track]] = defaultdict(list)
    album_titles: dict[str, set[str]] = defaultdict(set)
    for track in tracks:
        groups[track.album_key, track.migration_id].append(track)
        metadata = metadata_of(track)
        album_titles[metadata.album.strip().lower()].add(metadata.grouping_artist)

    known = collection_artists(db)
    whose = {
        migration_id: username
        for migration_id, username in db.execute(
            select(Migration.id, Member.username).join(
                Member, Member.id == Migration.member_id
            )
        )
    }
    albums = []
    for (key, migration_id), group in groups.items():
        group.sort(
            key=lambda t: (t.disc_number or 1, t.track_number or 0, t.title.lower())
        )
        first = metadata_of(group[0])
        albums.append(
            InboxAlbum(
                album=first.album,
                artist=first.grouping_artist,
                compilation=first.compilation,
                held_back=migration_id is not None,
                for_member=whose.get(migration_id) if migration_id else None,
                warnings=album_warnings(
                    [metadata_of(t) for t in group],
                    other_album_artists=album_titles[first.album.strip().lower()]
                    - {first.grouping_artist},
                    imported_by=album_importers(db, key) if first.album else [],
                    known_artists=known,
                ),
                tracks=[
                    InboxTrack(
                        **editable_tags(t),
                        seconds=t.seconds,
                        source_name=t.source_name,
                        warnings=track_warnings(metadata_of(t)),
                    )
                    for t in group
                ],
            )
        )
    albums.sort(key=lambda a: (a.artist.lower(), a.album.lower()))
    return Inbox(count=len(tracks), albums=albums)


class TrackSelection(BaseModel):
    track_ids: list[int]


def _owned_inbox_tracks(db: Session, member: Member, ids: list[int]) -> list[Track]:
    """The selected Tracks, which must all be in this Member's Inbox, and not
    on their way out of it."""
    tracks = [t for t in _inbox_tracks(db, member) if t.id in set(ids)]
    if len(tracks) != len(set(ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not in your Inbox.")
    adding = db.scalars(
        select(Job).where(
            Job.member_id == member.id,
            Job.kind == "add_to_collection",
            Job.status.in_(("queued", "running")),
        )
    )
    if any(set(ids) & set(job.payload["track_ids"]) for job in adding):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "These songs are being added to the Collection."
        )
    return tracks


@router.post("/discard")
def discard(
    body: TrackSelection, member: CurrentMember, db: Db, storage: StorageDep
) -> dict[str, int]:
    """Throw Tracks in the Inbox away, files and all."""
    tracks = _owned_inbox_tracks(db, member, body.track_ids)
    delete_tracks(db, storage, tracks)
    return {"discarded": len(tracks)}


@router.post("/add-to-collection", status_code=status.HTTP_202_ACCEPTED)
def add_to_collection(
    body: TrackSelection, member: CurrentMember, db: Db, worker: WorkerDep
) -> JobOut:
    """Add Inbox Tracks to the Collection and the Member's Library. A job
    moves the files. Jobs run one at a time in order, so tag edits made
    before this are saved first."""
    tracks = _owned_inbox_tracks(db, member, body.track_ids)
    tracks.sort(key=lambda t: (t.album_key, t.disc_number or 1, t.track_number or 0))
    payload = {"track_ids": [t.id for t in tracks]}
    return job_out(worker.submit(db, "add_to_collection", payload, member_id=member.id))


@handles("add_to_collection")
def run_add_to_collection(context: JobContext) -> None:
    """File each Track in the music folder and put it in the Library: the
    Member's own, or for one that a Migration held back, that of whom it is for.

    Where a file is going is saved in the job before it moves, and cleared
    once the Track is added, so a move cut off by a restart is finished then.
    """
    job, db, storage = context.job, context.db, context.storage
    member_id = job.member_id
    assert member_id is not None
    ids: list[int] = job.payload["track_ids"]
    result: dict[str, Any] = dict(job.result or {"added": 0})
    target: str | None = result.pop("moving", None)
    for n, track_id in enumerate(ids[job.done :], start=job.done + 1):
        track = db.get(Track, track_id)
        if track and track.in_inbox and track.imported_by_id == member_id:
            if target is None:
                target = storage.new_path(
                    track.path, metadata_of(track), Path(track.source_name).stem
                )
                context.progress(n - 1, len(ids), {**result, "moving": target})
            storage.move_to_music_folder(track.path, target)
            track.path = target
            track.in_inbox = False
            goes_to = member_id
            history = SongHistory()
            if track.migration_id is not None:
                goes_to = db.get_one(Migration, track.migration_id).member_id
                if waiting := db.get(WaitingHistory, track.id):
                    history = SongHistory(**waiting.history)
                    db.delete(waiting)
            track.imported_at = history.added_at or utcnow()
            if goes_to is not None:
                add_with_history(db, goes_to, track, history)
                fill_gaps(db, goes_to, dict.fromkeys(history.songs, track.id))
            result["added"] += 1
        target = None
        context.progress(n, len(ids), result)


@router.post("/edit", status_code=status.HTTP_202_ACCEPTED)
def edit_tags(
    body: TagEdit, member: CurrentMember, db: Db, worker: WorkerDep
) -> JobOut:
    """Fix the tags of Inbox Tracks: one, or several at once (such as a
    whole Album). A job writes them into the files."""
    changes = body.changes.given()
    if not changes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nothing to change.")
    tracks = _owned_inbox_tracks(db, member, body.track_ids)
    payload = {"track_ids": [t.id for t in tracks], "changes": changes}
    return job_out(worker.submit(db, "edit_tags", payload, member_id=member.id))


@handles("edit_tags")
def run_edit_tags(context: JobContext) -> None:
    """Write the changes into each file, then read the file back, so the
    database shows what the file says. Tracks that left the Inbox meanwhile
    (discarded or added to the Collection) are left alone."""
    job, db, storage = context.job, context.db, context.storage
    ids: list[int] = job.payload["track_ids"]
    changes: dict[str, Any] = job.payload["changes"]
    edited = 0
    for n, track_id in enumerate(ids, start=1):
        track = db.get(Track, track_id)
        if track and track.in_inbox and track.imported_by_id == job.member_id:
            retag(storage.inbox_file(track.path), track, changes)
            edited += 1
        context.progress(n, len(ids), {"edited": edited})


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
    """Make a JPEG or PNG the cover of Inbox Tracks, in their files."""
    tracks = _owned_inbox_tracks(db, member, track_ids)
    return job_out(
        start_set_artwork(db, worker, storage, member.id, tracks, image, inbox=True)
    )
