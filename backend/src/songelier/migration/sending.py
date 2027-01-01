"""The second half of a Migration: the music itself.

The page sends one song at a time, with a checksum it made on the computer.
Songs wait in the Inbox folder until all of their Album is here. A job then
puts the Album in the music folder (`placing.py`), and it appears in the
Collection whole. Albums that the plan holds back come last, and go into the
Admin's Inbox.

What is still to be sent is kept in the database, so that the page can be
closed, or the server restarted, at any moment.
"""

import dataclasses
import hashlib
import logging
import shutil
import uuid
from collections import Counter
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Literal

from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.orm import Session

from songelier.errors import Conflict, NoRoom, NotFound
from songelier.jobs import Worker
from songelier.migration.listening_history import history_of
from songelier.migration.placing import not_arrived
from songelier.migration.plan import Album, ScannedFile, Song
from songelier.migration.report import staging_name
from songelier.migration.review import plan_out, work_out
from songelier.migration.scan import BEGUN, round_under_way
from songelier.migration.songs_there import SongThere
from songelier.settings import Settings
from songelier.storage.audio_files import (
    EDITABLE,
    IMAGES,
    MAX_IMAGE_BYTES,
    TrackMetadata,
    cover_likeliness,
    disk_error,
    embed_artwork,
    image_type,
    read_metadata,
    write_tags,
)
from songelier.storage.backup import take_backup
from songelier.storage.files import KEEP_FREE, Storage
from songelier.storage.models import (
    Migration,
    MigrationAlbum,
    MigrationMatch,
    MigrationSong,
)

log = logging.getLogger(__name__)

# Why a song doesn't come along after all.
Skipped = Literal["gone", "unreadable"]
PROBLEMS: dict[Skipped, str] = {
    "gone": "It is no longer in the folder.",
    "unreadable": "The computer couldn't read it.",
}
NOT_A_SONG = "Songelier can't read it. It may be damaged."
NOT_TAGGED = "Songelier couldn't write its tags. It may be damaged."


class Sending(BaseModel):
    """How far the sending has come."""

    albums: int
    albums_done: int
    songs: int
    songs_done: int  # here, though the rest of the Album may not be
    size: int
    size_done: int
    problems: int  # songs that don't come along after all
    error: str | None  # why an Album couldn't join the Collection, if one couldn't


class SongToSend(BaseModel):
    id: int
    path: str
    size: int
    cover: str | None  # the path of a picture to send with it


def waits(song: type[MigrationSong]) -> ColumnElement[bool]:
    """Whether a song is still to be sent."""
    return song.inbox_path.is_(None) & song.problem.is_(None)


def progress(db: Session, migration: Migration) -> Sending:
    mine = MigrationAlbum.migration_id == migration.id
    albums, albums_done, error = db.execute(
        select(
            func.count(),
            func.count(MigrationAlbum.arrived_at),
            func.max(MigrationAlbum.error),
        ).where(mine)
    ).one()
    done = ~waits(MigrationSong)
    songs, songs_done, size, size_done, problems = db.execute(
        select(
            func.count(),
            func.count().filter(done),
            func.coalesce(func.sum(MigrationSong.size), 0),
            func.coalesce(func.sum(MigrationSong.size).filter(done), 0),
            func.count(MigrationSong.problem),
        )
        .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
        .where(mine)
    ).one()
    return Sending(
        albums=albums,
        albums_done=albums_done,
        songs=songs,
        songs_done=songs_done,
        size=size,
        size_done=size_done,
        problems=problems,
        error=error,
    )


def begin(
    db: Session,
    settings: Settings,
    storage: Storage,
    worker: Worker,
    migration: Migration,
) -> None:
    """Start sending the music, or go on with it."""
    if migration.status == "scan":
        if round_under_way(db) is not None:
            raise Conflict(
                "Music from the Watched folder is coming in. Try again in a minute."
            )
        _start(db, settings, storage, migration)
    elif migration.status == "upload":
        _try_again(db, worker, migration)
    else:
        raise Conflict("This Migration has ended.")
    if db.scalar(not_arrived(migration)) is None:  # nothing to wait for
        payload = {"migration_id": migration.id}
        worker.submit(db, "migration_finish", payload, member_id=None)
        db.refresh(migration)


def _start(
    db: Session, settings: Settings, storage: Storage, migration: Migration
) -> None:
    """Settle what is to be sent, after a backup."""
    files, plan = work_out(db, migration)
    albums = sorted(plan.albums, key=lambda a: bool(a.reasons))
    if migration.scanned_at is None:
        raise Conflict("Finish the scan first.")
    if not albums and not plan.there:
        raise Conflict("There is no music to move in.")
    require_room(storage, albums)
    try:
        take_backup(settings)
    except OSError as error:
        log.exception("The backup before a Migration failed")
        raise Conflict(
            "The database couldn't be backed up first, so nothing was started.",
        ) from error
    migration.plan = plan_out(migration, files, plan).model_dump(mode="json")
    remember(db, migration, albums, plan.there, files)


def _try_again(db: Session, worker: Worker, migration: Migration) -> None:
    """Put Albums in place that are all here, but couldn't be before."""
    whole = select(MigrationAlbum.id).where(
        MigrationAlbum.migration_id == migration.id,
        MigrationAlbum.arrived_at.is_(None),
        ~_waiting_songs.exists(),
    )
    for album_id in db.scalars(whole).all():
        _put_in_place(db, worker, album_id)


def require_room(storage: Storage, albums: list[Album]) -> None:
    """Room for all the music, which may be on two disks: what goes into the
    Inbox, and an Album waiting to be whole, are on the Inbox folder's."""
    held = sum(a.size for a in albums if a.reasons)
    straight_in = sum(a.size for a in albums if not a.reasons)
    needed: Counter[int] = Counter()
    for folder, size in (
        (storage.music_root, straight_in),
        (storage.inbox_dir, held + max((a.size for a in albums), default=0)),
    ):
        disk = folder.stat().st_dev
        needed[disk] += size
        room = shutil.disk_usage(folder).free - KEEP_FREE
        if needed[disk] > room:
            raise NoRoom(
                f"The server has too little disk space: the music takes"
                f" {needed[disk] / 1e9:.1f} GB, and there is room for"
                f" {max(room, 0) / 1e9:.1f} GB.",
            )


def remember(
    db: Session,
    migration: Migration,
    albums: list[Album],
    there: list[tuple[Song, SongThere]],
    files: list[ScannedFile],
) -> None:
    """Write down what is to be sent, what is there already, and that the sending
    has begun."""
    covers: dict[str, ScannedFile] = {}
    for file in files:
        if file.suffix not in IMAGES or file.size > MAX_IMAGE_BYTES:
            continue
        best = covers.get(file.folder)
        if best is None or _likeliness(file) > _likeliness(best):
            covers[file.folder] = file

    claimed = db.scalar(
        update(Migration)
        .where(Migration.id == migration.id, Migration.status == "scan")
        .values(status="upload")
        .returning(Migration.id)
    )
    if claimed is None:  # started twice at once
        db.rollback()
        raise Conflict(BEGUN)
    for album in albums:
        row = MigrationAlbum(
            migration_id=migration.id,
            title=album.title,
            artist=album.artist,
            held=bool(album.reasons),
            completes=bool(album.there),
        )
        db.add(row)
        db.flush()
        for song in album.songs:
            found = song.file.metadata
            cover = (
                None if found and found.has_artwork else covers.get(song.file.folder)
            )
            db.add(
                MigrationSong(
                    album_id=row.id,
                    path=song.file.path,
                    size=song.file.size,
                    cover=cover and cover.path,
                    tags=dataclasses.asdict(song.metadata),
                    history=history_of(song.entries).model_dump(mode="json"),
                )
            )
    for song, is_it in there:
        db.add(
            MigrationMatch(
                migration_id=migration.id,
                track_id=is_it.track_id,
                path=song.file.path,
                size=song.file.size,
                seconds=song.metadata.seconds,
                codec=song.metadata.codec,
                history=history_of(song.entries).model_dump(mode="json"),
            )
        )
    db.commit()


def _likeliness(picture: ScannedFile) -> tuple[bool, int]:
    return cover_likeliness(PurePosixPath(picture.path).name, picture.size)


def songs_to_send(db: Session, migration: Migration) -> list[SongToSend]:
    """What hasn't arrived yet, Album by Album."""
    rows = db.execute(
        select(
            MigrationSong.id,
            MigrationSong.path,
            MigrationSong.size,
            MigrationSong.cover,
        )
        .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
        .where(MigrationAlbum.migration_id == migration.id, waits(MigrationSong))
        .order_by(MigrationAlbum.id, MigrationSong.id)
    )
    return [SongToSend(**row._mapping) for row in rows]


def waited_for(db: Session, migration: Migration, song_id: int) -> MigrationSong:
    """A song of this Migration, while its music is being sent."""
    song = db.scalar(
        select(MigrationSong)
        .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
        .where(MigrationSong.id == song_id, MigrationAlbum.migration_id == migration.id)
    )
    if song is None or migration.status != "upload":
        raise NotFound("This Migration has ended.")
    return song


def receive(
    db: Session,
    storage: Storage,
    worker: Worker,
    migration: Migration,
    song: MigrationSong,
    sent: BinaryIO,
    sha256: str,
    picture: bytes,
) -> str | None:
    """Take in a song, with a picture for its cover if it has none. Gives why it
    doesn't come along after all, if it doesn't. Sending one again that is here
    already changes nothing."""
    if song.inbox_path or song.problem:
        return song.problem
    # The last song ends the Migration, which forgets its songs.
    album_id = song.album_id

    def copy(path: Path) -> None:
        with path.open("xb") as out:
            shutil.copyfileobj(sent, out)
        with path.open("rb") as saved:
            if hashlib.file_digest(saved, "sha256").hexdigest() != sha256.lower():
                raise Conflict("The song was damaged on the way.")

    problem = take_in(db, storage, migration, song, copy, picture)
    _put_in_place_if_whole(db, worker, album_id)
    return problem


def take_in(
    db: Session,
    storage: Storage,
    migration: Migration,
    song: MigrationSong,
    copy: Callable[[Path], object],
    picture: bytes,
) -> str | None:
    """Keep a song where it waits for the rest of its Album: `copy` writes its
    file to the path it is given. Gives why it doesn't come along after all, if
    it doesn't."""
    path = storage.staging(staging_name(migration.id)) / (
        uuid.uuid4().hex + PurePosixPath(song.path).suffix.lower()
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = False
    try:
        copy(path)
        tags, problem = make_ready(path, TrackMetadata(**song.tags), picture)
        if tags is None:
            _settle(db, song.id, problem=problem)
        else:
            kept = _settle(
                db,
                song.id,
                inbox_path=path.relative_to(storage.inbox_dir).as_posix(),
                tags=dataclasses.asdict(tags),
            )
    finally:
        if not kept:
            path.unlink(missing_ok=True)
    return problem


def make_ready(
    path: Path, wanted: TrackMetadata, picture: bytes
) -> tuple[TrackMetadata | None, str | None]:
    """Give the copy the tags of the plan, and a cover if it has none. What it
    says then, or why it can't be used. Trouble with the disk isn't the song's
    fault: that is raised, so that the song is sent again."""
    try:
        found = read_metadata(path)
    except Exception as error:
        if trouble := disk_error(error):
            raise trouble from error
        log.exception("Reading a migrated song failed")
        found = None
    if found is None:
        return None, NOT_A_SONG
    try:
        changed = {f for f in EDITABLE if getattr(found, f) != getattr(wanted, f)}
        if changed:
            write_tags(path, wanted, changed)
        mime = image_type(picture) if len(picture) <= MAX_IMAGE_BYTES else None
        if mime and not found.has_artwork:
            embed_artwork(path, picture, mime)
        written = read_metadata(path)
    except Exception as error:
        if trouble := disk_error(error):
            raise trouble from error
        log.exception("Writing a migrated song's tags failed")
        written = None
    return written, None if written else NOT_TAGGED


def _settle(db: Session, song_id: int, **values: object) -> bool:
    """Write down what became of a song. False when that is settled already, as
    by a second tab, or the Migration was stopped meanwhile."""
    settled = db.scalar(
        update(MigrationSong)
        .where(MigrationSong.id == song_id, waits(MigrationSong))
        .values(**values)
        .returning(MigrationSong.id)
    )
    db.commit()
    return settled is not None


def skip(db: Session, worker: Worker, song: MigrationSong, reason: Skipped) -> str:
    """Go on without a song that the page can't send, so that the rest of its
    Album can come in. Gives the reason in words."""
    album_id, problem = song.album_id, PROBLEMS[reason]
    _settle(db, song.id, problem=problem)
    _put_in_place_if_whole(db, worker, album_id)
    return problem


def give_up(db: Session, song: MigrationSong, problem: str) -> None:
    """Go on without a song, for the reason given."""
    _settle(db, song.id, problem=problem)


# Those of an Album, in a query of Albums.
_waiting_songs = select(MigrationSong.id).where(
    MigrationSong.album_id == MigrationAlbum.id, waits(MigrationSong)
)


def _put_in_place_if_whole(db: Session, worker: Worker, album_id: int) -> None:
    waiting = select(MigrationSong.id).where(
        MigrationSong.album_id == album_id, waits(MigrationSong)
    )
    if db.scalar(waiting.limit(1)) is None:
        _put_in_place(db, worker, album_id)


def _put_in_place(db: Session, worker: Worker, album_id: int) -> None:
    worker.submit(db, "migration_album", {"album_id": album_id}, member_id=None)


def stop(db: Session, worker: Worker, migration: Migration, *, keep: bool) -> None:
    """End a Migration early, with or without what has arrived. A job does it,
    after Albums that are being put in place."""
    claimed = db.scalar(
        update(Migration)
        .where(Migration.id == migration.id, Migration.status == "upload")
        .values(status="stopping")
        .returning(Migration.id)
    )
    db.commit()
    if claimed is None:
        raise Conflict("The music of this Migration isn't being sent.")
    payload = {"migration_id": migration.id, "keep": keep}
    worker.submit(db, "migration_stop", payload, member_id=None)
    db.refresh(migration)
