"""The second half of a Migration: the music itself.

The page sends one song at a time, with a checksum it made on the computer.
Songs wait in the Inbox folder until all of their Album is here. A job then
puts the Album in the music folder, and it appears in the Collection whole.
Albums that the plan holds back come last, and go into the Admin's Inbox.

What is still to be sent is kept in the database, so that the page can be
closed, or the server restarted, at any moment.
"""

import dataclasses
import hashlib
import logging
import shutil
import uuid
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import Select, select, update
from sqlalchemy.orm import Session

from songelier.api.uploads import UploadRoute
from songelier.audio_files import (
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
from songelier.backup import take_backup
from songelier.deps import Db, SettingsDep, StorageDep, WorkerDep
from songelier.jobs import JobContext, Worker, handles
from songelier.listening_history import SongHistory, add_with_history, history_of
from songelier.migrate import (
    BEGUN,
    AnyMigration,
    CurrentAdmin,
    MigrationOut,
    MyMigration,
    current_admin,
    migration_out,
    plan_out,
    router,
    waits,
    work_out,
)
from songelier.migration_plan import Album, ScannedFile, Song
from songelier.migration_report import finish, staging_name
from songelier.models import (
    Migration,
    MigrationAlbum,
    MigrationMatch,
    MigrationSong,
    Track,
    WaitingHistory,
    utcnow,
)
from songelier.songs_there import SongThere
from songelier.storage import KEEP_FREE, Storage
from songelier.tracks import delete_tracks

log = logging.getLogger(__name__)

uploads = APIRouter(
    prefix="/api/migrations",
    dependencies=[Depends(current_admin)],
    route_class=UploadRoute,
)

# Why a song doesn't come along after all.
Skipped = Literal["gone", "unreadable"]
PROBLEMS: dict[Skipped, str] = {
    "gone": "It is no longer in the folder.",
    "unreadable": "The computer couldn't read it.",
}
NOT_A_SONG = "Songelier can't read it. It may be damaged."
NOT_TAGGED = "Songelier couldn't write its tags. It may be damaged."


class SongToSend(BaseModel):
    id: int
    path: str
    size: int
    cover: str | None  # the path of a picture to send with it


class SongsToSend(BaseModel):
    songs: list[SongToSend]  # Album by Album


class Received(BaseModel):
    problem: str | None  # why the song doesn't come along after all


class Skip(BaseModel):
    reason: Skipped


class Stop(BaseModel):
    keep: bool  # what has arrived in the Collection


@router.post("/{migration_id}/upload")
def begin(
    migration: MyMigration,
    admin: CurrentAdmin,
    db: Db,
    settings: SettingsDep,
    storage: StorageDep,
    worker: WorkerDep,
) -> MigrationOut:
    """Start sending the music, or go on with it."""
    if migration.status == "scan":
        files, plan = work_out(db, migration)
        albums = sorted(plan.albums, key=lambda a: bool(a.reasons))
        if migration.scanned_at is None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Finish the scan first.")
        if not albums and not plan.there:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "There is no music to move in."
            )
        _require_room(storage, albums)
        try:
            take_backup(settings)
        except OSError as error:
            log.exception("The backup before a Migration failed")
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "The database couldn't be backed up first, so nothing was started.",
            ) from error
        migration.plan = plan_out(migration, files, plan).model_dump(mode="json")
        _remember(db, migration, albums, plan.there, files)
    elif migration.status == "upload":
        # Albums that are all here, but couldn't be put in place.
        whole = select(MigrationAlbum.id).where(
            MigrationAlbum.migration_id == migration.id,
            MigrationAlbum.arrived_at.is_(None),
            ~_waiting_songs.exists(),
        )
        for album_id in db.scalars(whole).all():
            _put_in_place(db, worker, album_id)
    else:
        raise HTTPException(status.HTTP_409_CONFLICT, "This Migration has ended.")
    if db.scalar(_not_arrived(migration)) is None:  # nothing to wait for
        payload = {"migration_id": migration.id}
        worker.submit(db, "migration_finish", payload, member_id=None)
        db.refresh(migration)
    return migration_out(db, migration, admin)


def _require_room(storage: Storage, albums: list[Album]) -> None:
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
            raise HTTPException(
                status.HTTP_507_INSUFFICIENT_STORAGE,
                f"The server has too little disk space: the music takes"
                f" {needed[disk] / 1e9:.1f} GB, and there is room for"
                f" {max(room, 0) / 1e9:.1f} GB.",
            )


def _remember(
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
        raise HTTPException(status.HTTP_409_CONFLICT, BEGUN)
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


@router.get("/{migration_id}/songs")
def songs_to_send(migration: MyMigration, db: Db) -> SongsToSend:
    """What hasn't arrived yet."""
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
    return SongsToSend(songs=[SongToSend(**row._mapping) for row in rows])


def _get_song(song_id: int, migration: MyMigration, db: Db) -> MigrationSong:
    song = db.scalar(
        select(MigrationSong)
        .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
        .where(MigrationSong.id == song_id, MigrationAlbum.migration_id == migration.id)
    )
    if song is None or migration.status != "upload":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This Migration has ended.")
    return song


WaitedFor = Annotated[MigrationSong, Depends(_get_song)]


@uploads.post("/{migration_id}/songs/{song_id}")
def receive(
    file: Annotated[UploadFile, File()],
    sha256: Annotated[str, Form()],
    song: WaitedFor,
    migration: MyMigration,
    db: Db,
    storage: StorageDep,
    worker: WorkerDep,
    cover: UploadFile | None = None,
) -> Received:
    """A song, with a picture for its cover if it has none. Sending one again
    that is here already changes nothing."""
    if song.inbox_path or song.problem:
        return Received(problem=song.problem)
    # The last song ends the Migration, which forgets its songs.
    album_id = song.album_id
    path = storage.staging(staging_name(migration.id)) / (
        uuid.uuid4().hex + PurePosixPath(song.path).suffix.lower()
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = False
    try:
        with path.open("xb") as out:
            shutil.copyfileobj(file.file, out)
        with path.open("rb") as saved:
            if hashlib.file_digest(saved, "sha256").hexdigest() != sha256.lower():
                raise HTTPException(
                    status.HTTP_409_CONFLICT, "The song was damaged on the way."
                )
        picture = cover.file.read(MAX_IMAGE_BYTES + 1) if cover else b""
        tags, problem = _make_ready(path, TrackMetadata(**song.tags), picture)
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
    _put_in_place_if_whole(db, worker, album_id)
    return Received(problem=problem)


def _make_ready(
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


@router.post("/{migration_id}/songs/{song_id}/skip")
def skip(body: Skip, song: WaitedFor, db: Db, worker: WorkerDep) -> Received:
    """Go on without a song that the page can't send, so that the rest of its
    Album can come in."""
    album_id, problem = song.album_id, PROBLEMS[body.reason]
    _settle(db, song.id, problem=problem)
    _put_in_place_if_whole(db, worker, album_id)
    return Received(problem=problem)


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


@handles("migration_album")
def run_put_in_place(context: JobContext) -> None:
    """Move an Album that is all here into the music folder, or into the
    Admin's Inbox if it is held back, then add all its songs to the Collection
    or the Inbox at once. The last Album ends the Migration.

    It can run twice, after a restart or when the Admin tries again.
    """
    db, storage = context.db, context.storage
    album = db.get(MigrationAlbum, context.job.payload["album_id"])
    if album is None:  # stopped meanwhile
        return
    migration = db.get_one(Migration, album.migration_id)
    songs = list(
        db.scalars(
            select(MigrationSong)
            .where(
                MigrationSong.album_id == album.id,
                MigrationSong.inbox_path.is_not(None),
            )
            .order_by(MigrationSong.id)
        )
    )
    if album.arrived_at is None:
        try:
            _move(db, storage, migration, album, songs)
            _add(db, migration, album, songs)
        except Exception as error:
            db.rollback()
            _forget_targets(storage, songs)
            album.error = (
                error.strerror if isinstance(error, OSError) else None
            ) or "Something went wrong on the server."
            db.commit()
            raise
    _finish_if_done(db, storage, migration)


def _not_arrived(migration: Migration) -> Select[int]:
    return (
        select(MigrationAlbum.id)
        .where(
            MigrationAlbum.migration_id == migration.id,
            MigrationAlbum.arrived_at.is_(None),
        )
        .limit(1)
    )


def _finish_if_done(db: Session, storage: Storage, migration: Migration) -> None:
    if migration.status == "upload" and db.scalar(_not_arrived(migration)) is None:
        finish(db, storage, migration)


@handles("migration_finish")
def run_finish(context: JobContext) -> None:
    """End a Migration that has nothing left to send, or never had."""
    migration = context.db.get_one(Migration, context.job.payload["migration_id"])
    _finish_if_done(context.db, context.storage, migration)


def _move(
    db: Session,
    storage: Storage,
    migration: Migration,
    album: MigrationAlbum,
    songs: list[MigrationSong],
) -> None:
    """Each song's place is saved before its file moves, so that a move cut off
    by a restart is finished then."""
    for song in songs:
        assert song.inbox_path
        if album.held:
            if migration.started_by_id is None:
                raise RuntimeError("The Inbox this goes into is gone.")
            target = storage.inbox_path(migration.started_by_id, song.inbox_path)
            song.target = target
            db.commit()
            storage.move_within_inbox(song.inbox_path, target)
            continue
        if song.target is None:
            song.target = storage.new_path(
                song.inbox_path,
                TrackMetadata(**song.tags),
                PurePosixPath(song.path).stem,
            )
            db.commit()
        storage.move_to_music_folder(song.inbox_path, song.target)


def _forget_targets(storage: Storage, songs: list[MigrationSong]) -> None:
    """Choose again next time where files go that haven't moved: another file
    may be there by then."""
    for song in songs:
        if song.inbox_path and storage.inbox_file(song.inbox_path).exists():
            song.target = None


def _add(
    db: Session, migration: Migration, album: MigrationAlbum, songs: list[MigrationSong]
) -> None:
    now = utcnow()
    for song in songs:
        assert song.target
        metadata = TrackMetadata(**song.tags)
        history = SongHistory(**song.history)
        track = Track(
            **dataclasses.asdict(metadata),
            album_key=metadata.album_key,
            path=song.target,
            source_name=PurePosixPath(song.path).name,
            in_inbox=album.held,
            imported_by_id=migration.started_by_id,
            imported_at=now if album.held else history.added_at or now,
            migration_id=migration.id if album.held else None,
            source_path=song.path,
        )
        db.add(track)
        db.flush()
        song.track_id = track.id
        if album.held:
            db.add(WaitingHistory(track_id=track.id, history=song.history))
        elif migration.member_id is not None:
            add_with_history(db, migration.member_id, track, history)
    album.arrived_at, album.error = now, None
    db.commit()


@router.post("/{migration_id}/stop")
def stop(
    body: Stop, migration: AnyMigration, admin: CurrentAdmin, db: Db, worker: WorkerDep
) -> MigrationOut:
    """End a Migration early. Any Admin can, so that nobody's keeps the others
    from starting one. A job does it, after Albums that are being put in place."""
    claimed = db.scalar(
        update(Migration)
        .where(Migration.id == migration.id, Migration.status == "upload")
        .values(status="stopping")
        .returning(Migration.id)
    )
    db.commit()
    if claimed is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "The music of this Migration isn't being sent."
        )
    payload = {"migration_id": migration.id, "keep": body.keep}
    worker.submit(db, "migration_stop", payload, member_id=None)
    db.refresh(migration)
    return migration_out(db, migration, admin)


@handles("migration_stop")
def run_stop(context: JobContext) -> None:
    """Remove Albums that aren't whole, and unless they are kept, the songs this
    Migration added to the Collection and the Inbox. Others are never touched."""
    db, storage = context.db, context.storage
    migration = db.get_one(Migration, context.job.payload["migration_id"])
    if migration.status != "stopping":  # it had finished when the app stopped
        return
    keep: bool = context.job.payload["keep"]
    try:
        songs = (
            select(MigrationSong)
            .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
            .where(MigrationAlbum.migration_id == migration.id)
        )
        halfway = songs.add_columns(MigrationAlbum.held).where(
            MigrationAlbum.arrived_at.is_(None), MigrationSong.target.is_not(None)
        )
        for song, held in db.execute(halfway).all():
            if storage.inbox_file(song.inbox_path).exists():
                continue
            if held:
                storage.discard_from_inbox(song.target)
            else:
                storage.delete_from_music_folder(song.target)
        if not keep:
            added = select(Track).where(
                Track.id.in_(songs.with_only_columns(MigrationSong.track_id))
            )
            delete_tracks(db, storage, db.scalars(added).all())
        finish(db, storage, migration, removed=not keep)
    except Exception:
        db.rollback()
        migration.status = "upload"  # so that it can be stopped again
        db.commit()
        raise
