"""Migration: the page with which an Admin moves a whole music collection in. What
happens is in `songelier.migration`."""

import dataclasses
import hashlib
import logging
import shutil
import uuid
from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from songelier.api.auth import require_admin
from songelier.api.uploads import UploadRoute
from songelier.audio_files import MAX_IMAGE_BYTES, TrackMetadata
from songelier.backup import take_backup
from songelier.deps import Db, SettingsDep, StorageDep, WorkerDep
from songelier.errors import Conflict, NotAllowed, NotFound, Refused
from songelier.migration import report as reports
from songelier.migration.itunes_library import read_library
from songelier.migration.placing import not_arrived
from songelier.migration.report import FinishedMigration, ReportOut, staging_name
from songelier.migration.review import PlanOut, plan_out, work_out
from songelier.migration.sending import (
    BEGUN,
    PROBLEMS,
    Sending,
    Skipped,
    SongToSend,
    make_ready,
    progress,
    put_in_place,
    put_in_place_if_whole,
    remember,
    require_room,
    settle,
    waiting_songs,
    waits,
)
from songelier.models import (
    Member,
    Migration,
    MigrationAlbum,
    MigrationFile,
    MigrationSong,
    utcnow,
)

log = logging.getLogger(__name__)

# Room for a library file of about 50,000 songs.
MAX_LIBRARY_BYTES = 100_000_000

current_admin = require_admin("Only Admins can move music in.")
CurrentAdmin = Annotated[Member, Depends(current_admin)]

router = APIRouter(prefix="/api/migrations", dependencies=[Depends(current_admin)])
uploads = APIRouter(
    prefix="/api/migrations",
    dependencies=[Depends(current_admin)],
    route_class=UploadRoute,
)
# The music itself takes more room than the library file.
song_uploads = APIRouter(
    prefix="/api/migrations",
    dependencies=[Depends(current_admin)],
    route_class=UploadRoute,
)

Path = Annotated[str, Field(min_length=1, max_length=4000)]
# The page cuts longer tags off, as nobody meant them as a name.
Text = Annotated[str, Field(max_length=500)]
Number = Annotated[int, Field(ge=1, le=9999)]


class Tags(BaseModel):
    """A song's tags and sound as the page read them: a TrackMetadata."""

    title: Text = ""
    artist: Text = ""
    album: Text = ""
    album_artist: Text = ""
    genre: Text = ""
    year: Number | None = None
    track_number: Number | None = None
    track_count: Number | None = None
    disc_number: Number | None = None
    disc_count: Number | None = None
    compilation: bool = False
    has_artwork: bool = False
    seconds: Annotated[float, Field(ge=0)] = 0
    codec: Annotated[str, Field(max_length=20)] = ""


class FileVersion(BaseModel):
    """Which file, and which version of it."""

    path: Path
    size: Annotated[int, Field(ge=0)]
    modified: int


class FoundFile(FileVersion):
    tags: Tags | None = None
    has_video: bool = False


class Found(BaseModel):
    """A portion of the scan: files that are new or have changed, and paths
    that are no longer there."""

    files: Annotated[list[FoundFile], Field(max_length=1000)] = []
    gone: list[Path] = []


class NewMigration(BaseModel):
    folder: Annotated[str, Field(min_length=1, max_length=500)]
    member_id: int | None = None


class MigrationChange(BaseModel):
    """What to change; anything left out stays."""

    member_id: int | None = None
    skip_folders: list[Path] = []
    skip_albums: list[str] = []
    keep_names: Annotated[list[Text], Field(max_length=10_000)] = []


class ScanDone(BaseModel):
    other_files: Annotated[int, Field(ge=0)] = 0


class MigrationOut(BaseModel):
    id: int
    folder: str
    status: str  # see models.Migration
    sending: Sending | None  # None until it has begun
    started_by: str | None  # None once that Admin is removed
    mine: bool  # only the Admin who started it can go on with it
    member_id: int | None
    scanned_at: datetime | None
    files: int
    library_file: FileVersion | None
    skip_folders: list[str]
    skip_albums: list[str]
    keep_names: list[str]


class CurrentMigration(BaseModel):
    migration: MigrationOut | None


def migration_out(db: Session, migration: Migration, admin: Member) -> MigrationOut:
    files = db.scalar(
        select(func.count())
        .select_from(MigrationFile)
        .where(MigrationFile.migration_id == migration.id)
    )
    return MigrationOut(
        id=migration.id,
        folder=migration.folder,
        status=migration.status,
        sending=None if migration.status == "scan" else progress(db, migration),
        started_by=migration.started_by.username if migration.started_by else None,
        mine=migration.started_by_id == admin.id,
        member_id=migration.member_id,
        scanned_at=migration.scanned_at,
        files=files or 0,
        library_file=migration.library_file,  # type: ignore[arg-type]
        skip_folders=migration.skip_folders,
        skip_albums=migration.skip_albums,
        keep_names=migration.keep_names,
    )


def _get(migration_id: int, db: Db) -> Migration:
    migration = db.get(Migration, migration_id)
    if migration is None:
        raise NotFound("This Migration is gone.")
    return migration


AnyMigration = Annotated[Migration, Depends(_get)]


def _get_mine(migration: AnyMigration, admin: CurrentAdmin) -> Migration:
    if migration.started_by_id != admin.id:
        raise NotAllowed("Only the Admin who started this Migration can go on with it.")
    return migration


MyMigration = Annotated[Migration, Depends(_get_mine)]


def _get_scan(migration: MyMigration) -> Migration:
    if migration.status != "scan":
        raise Conflict(BEGUN)
    return migration


# One that can still be scanned and changed.
MyScan = Annotated[Migration, Depends(_get_scan)]


def _check_member(db: Session, member_id: int | None) -> None:
    if member_id is not None and db.get(Member, member_id) is None:
        raise Refused("There is no such Member.")


_unfinished = select(Migration).where(Migration.finished_at.is_(None)).limit(1)


@router.get("/current")
def current(admin: CurrentAdmin, db: Db) -> CurrentMigration:
    """The Migration under way, whoever started it."""
    migration = db.scalar(_unfinished)
    return CurrentMigration(migration=migration and migration_out(db, migration, admin))


@router.post("", status_code=status.HTTP_201_CREATED)
def start(body: NewMigration, admin: CurrentAdmin, db: Db) -> MigrationOut:
    _check_member(db, body.member_id)
    if db.scalar(_unfinished) is not None:
        raise Conflict("There is a Migration under way already.")
    migration = Migration(
        started_by_id=admin.id, member_id=body.member_id, folder=body.folder
    )
    db.add(migration)
    db.commit()
    return migration_out(db, migration, admin)


@router.patch("/{migration_id}")
def change(
    body: MigrationChange, migration: MyScan, admin: CurrentAdmin, db: Db
) -> MigrationOut:
    changes = body.model_dump(include=body.model_fields_set)
    _check_member(db, changes.get("member_id"))
    if "keep_names" in changes and "skip_albums" not in changes:
        _keep_names(db, migration, changes.pop("keep_names"))
    for name, value in changes.items():
        setattr(migration, name, value)
    db.commit()
    return migration_out(db, migration, admin)


def _keep_names(db: Session, migration: Migration, names: list[str]) -> None:
    """Change which names stay as they are. An Album's key has its artist in it,
    so the Albums that are unticked are found again by their songs."""
    if not migration.skip_albums:
        migration.keep_names = names
        return
    _, before = work_out(db, migration)
    unticked = {s.file.path for a in before.left_out for s in a.songs}
    found = {a.key for a in before.left_out}
    others = [key for key in migration.skip_albums if key not in found]
    migration.skip_albums = others
    migration.keep_names = names
    _, after = work_out(db, migration)
    migration.skip_albums = others + [
        album.key
        for album in after.albums + after.complete
        if all(s.file.path in unticked for s in album.all_songs)
    ]


@router.delete("/{migration_id}", status_code=status.HTTP_204_NO_CONTENT)
def forget(migration: AnyMigration, db: Db) -> None:
    """Drop the scan. Any Admin can, so that nobody's keeps the others from
    starting one."""
    if migration.status != "scan":
        raise Conflict(BEGUN)
    db.delete(migration)
    db.commit()


@router.get("/{migration_id}/files")
def known_files(migration: MyScan, db: Db) -> list[FileVersion]:
    """What the scan has found so far, so that the page reads only the rest."""
    rows = db.execute(
        select(MigrationFile.path, MigrationFile.size, MigrationFile.modified).where(
            MigrationFile.migration_id == migration.id
        )
    )
    return [FileVersion(path=p, size=s, modified=m) for p, s, m in rows]


@router.post("/{migration_id}/files", status_code=status.HTTP_204_NO_CONTENT)
def add_files(body: Found, migration: MyScan, db: Db) -> None:
    if body.files:
        new = insert(MigrationFile)
        db.execute(
            new.on_conflict_do_update(
                index_elements=["migration_id", "path"],
                set_={
                    name: new.excluded[name]
                    for name in ("size", "modified", "tags", "has_video")
                },
            ),
            [{"migration_id": migration.id, **f.model_dump()} for f in body.files],
        )
    gone = set(body.gone)
    if gone:
        db.execute(
            delete(MigrationFile).where(
                MigrationFile.migration_id == migration.id, MigrationFile.path.in_(gone)
            )
        )
    if migration.library_file and migration.library_file["path"] in gone:
        migration.library_file = migration.library = None
    db.commit()


@uploads.post("/{migration_id}/library", status_code=status.HTTP_204_NO_CONTENT)
def add_library(
    file: Annotated[UploadFile, File()],
    path: Annotated[str, Form()],
    modified: Annotated[int, Form()],
    migration: MyScan,
    db: Db,
) -> None:
    """The library file in the folder. A new one takes the place of the old."""
    data = file.file.read()
    migration.library = read_library(data)
    migration.library_file = {"path": path, "size": len(data), "modified": modified}
    db.commit()


@router.post("/{migration_id}/scanned", status_code=status.HTTP_204_NO_CONTENT)
def scanned(body: ScanDone, migration: MyScan, db: Db) -> None:
    """The page has been through the whole folder."""
    migration.other_files = body.other_files
    migration.scanned_at = utcnow()
    db.commit()


@router.get("/{migration_id}/plan")
def plan(migration: AnyMigration, db: Db) -> PlanOut:
    """What would happen, with the folders and Albums the Admin unticked left
    out."""
    if migration.plan:  # as it was when the sending began
        return PlanOut.model_validate(migration.plan)
    files, made = work_out(db, migration)
    return plan_out(migration, files, made)


# Sending the music.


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
    elif migration.status == "upload":
        # Albums that are all here, but couldn't be put in place.
        whole = select(MigrationAlbum.id).where(
            MigrationAlbum.migration_id == migration.id,
            MigrationAlbum.arrived_at.is_(None),
            ~waiting_songs.exists(),
        )
        for album_id in db.scalars(whole).all():
            put_in_place(db, worker, album_id)
    else:
        raise Conflict("This Migration has ended.")
    if db.scalar(not_arrived(migration)) is None:  # nothing to wait for
        payload = {"migration_id": migration.id}
        worker.submit(db, "migration_finish", payload, member_id=None)
        db.refresh(migration)
    return migration_out(db, migration, admin)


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
        raise NotFound("This Migration has ended.")
    return song


WaitedFor = Annotated[MigrationSong, Depends(_get_song)]


@song_uploads.post("/{migration_id}/songs/{song_id}")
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
                raise Conflict("The song was damaged on the way.")
        picture = cover.file.read(MAX_IMAGE_BYTES + 1) if cover else b""
        tags, problem = make_ready(path, TrackMetadata(**song.tags), picture)
        if tags is None:
            settle(db, song.id, problem=problem)
        else:
            kept = settle(
                db,
                song.id,
                inbox_path=path.relative_to(storage.inbox_dir).as_posix(),
                tags=dataclasses.asdict(tags),
            )
    finally:
        if not kept:
            path.unlink(missing_ok=True)
    put_in_place_if_whole(db, worker, album_id)
    return Received(problem=problem)


@router.post("/{migration_id}/songs/{song_id}/skip")
def skip(body: Skip, song: WaitedFor, db: Db, worker: WorkerDep) -> Received:
    """Go on without a song that the page can't send, so that the rest of its
    Album can come in."""
    album_id, problem = song.album_id, PROBLEMS[body.reason]
    settle(db, song.id, problem=problem)
    put_in_place_if_whole(db, worker, album_id)
    return Received(problem=problem)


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
        raise Conflict("The music of this Migration isn't being sent.")
    payload = {"migration_id": migration.id, "keep": body.keep}
    worker.submit(db, "migration_stop", payload, member_id=None)
    db.refresh(migration)
    return migration_out(db, migration, admin)


# Reports.


class FinishedMigrations(BaseModel):
    migrations: list[FinishedMigration]


@router.get("")
def finished(db: Db) -> FinishedMigrations:
    """Earlier Migrations, the latest first."""
    return FinishedMigrations(migrations=reports.finished(db))


def _report(migration: AnyMigration, db: Db) -> ReportOut:
    return reports.report_of(db, migration)


Report = Annotated[ReportOut, Depends(_report)]


@router.get("/{migration_id}/report")
def report(report: Report) -> ReportOut:
    return report


@router.get("/{migration_id}/report.txt")
def report_as_text(report: Report) -> Response:
    """The report as a file to keep."""
    name = f"Migration {report.finished_at:%Y-%m-%d}.txt"
    return Response(
        # With a mark at the start that tells Windows how it is encoded.
        "﻿" + reports.as_text(report),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
