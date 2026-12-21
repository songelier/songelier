"""Import: uploaded files land in the Member's private Inbox (ADR-0005). Nothing is
ever deduplicated (ADR-0001); the Inbox only warns.
"""

import dataclasses
import logging
import shutil
import uuid
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, BinaryIO, NamedTuple

from sqlalchemy.orm import Session

from songelier.errors import NO_ROOM, NoRoom
from songelier.jobs import JobContext, Worker, handles
from songelier.music.tracks import columns_of
from songelier.storage.audio_files import (
    IMAGES,
    OTHER_AUDIO,
    READABLE_AUDIO,
    TrackMetadata,
    embed_artwork,
    pick_cover,
    read_metadata,
)
from songelier.storage.files import (
    JUNK,
    Storage,
    UnpackError,
    has_room,
    safe_file_name,
    unpack_zip,
)
from songelier.storage.models import Job, Member, Track

log = logging.getLogger(__name__)


class SentFile(NamedTuple):
    name: str
    size: int
    content: BinaryIO


def start_import(
    db: Session,
    worker: Worker,
    storage: Storage,
    member: Member,
    files: Iterable[SentFile],
) -> Job:
    """Save files that were sent (audio, cover images, zips), and start the job
    that does the rest."""
    staging = uuid.uuid4().hex
    loose = storage.staging(staging) / "files" / LOOSE
    zips = storage.staging(staging) / "zips"
    try:
        for n, sent in enumerate(files):
            name = safe_file_name(Path(sent.name).name)
            if name.lower().endswith(".zip"):
                # Zips are unpacked by the job: a big one takes a while.
                target = zips / f"{n:04d}" / name
            else:
                target = _free_name(loose / name)
            if not has_room(storage.inbox_dir, sent.size):
                raise NoRoom(NO_ROOM)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                shutil.copyfileobj(sent.content, out)
    except Exception:
        shutil.rmtree(storage.staging(staging), ignore_errors=True)
        raise
    return worker.submit(db, "import", {"staging": staging}, member_id=member.id)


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
                **columns_of(metadata),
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
    staged = context.storage.staging(context.job.payload["staging"])
    import_staged(context, staged, context.job.result or new_result())


def new_result() -> dict[str, Any]:
    """What an Import says when it's done, so far."""
    return {"added": 0, "skipped": [], "ignored": []}


def import_staged(context: JobContext, staged: Path, result: dict[str, Any]) -> None:
    """The work of an Import, on files staged in `staged / "files"` and zips in
    `staged / "zips"`. Other jobs that bring songs in, such as a download, use it
    too. The staged folder is removed when it's done."""
    job, db, storage = context.job, context.db, context.storage
    member_id = job.member_id
    assert member_id is not None
    files = staged / "files"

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
