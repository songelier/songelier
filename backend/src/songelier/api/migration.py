"""Migration: the page with which an Admin moves a whole music collection in. What
happens is in `songelier.migration`."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from songelier.api.auth import require_admin
from songelier.api.uploads import UploadRoute, cover_bytes
from songelier.deps import Db, SettingsDep, StorageDep, WorkerDep
from songelier.errors import NotAllowed, NotFound
from songelier.migration import report as reports
from songelier.migration import scan, sending
from songelier.migration.report import FinishedMigration, ReportOut
from songelier.migration.review import PlanOut, plan_out, work_out
from songelier.migration.scan import check_scanning, under_way
from songelier.migration.sending import Sending, Skipped, SongToSend, progress
from songelier.storage.models import (
    Member,
    Migration,
    MigrationFile,
    MigrationSong,
    utcnow,
)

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
    if migration.watched:
        raise NotAllowed("The Watched folder's music comes in by itself.")
    if migration.started_by_id != admin.id:
        raise NotAllowed("Only the Admin who started this Migration can go on with it.")
    return migration


MyMigration = Annotated[Migration, Depends(_get_mine)]


def _get_scan(migration: MyMigration) -> Migration:
    check_scanning(migration)
    return migration


# One that can still be scanned and changed.
MyScan = Annotated[Migration, Depends(_get_scan)]


@router.get("/current")
def current(admin: CurrentAdmin, db: Db) -> CurrentMigration:
    """The Migration under way, whoever started it."""
    migration = under_way(db)
    return CurrentMigration(migration=migration and migration_out(db, migration, admin))


@router.post("", status_code=status.HTTP_201_CREATED)
def start(body: NewMigration, admin: CurrentAdmin, db: Db) -> MigrationOut:
    migration = scan.start(db, admin, body.member_id, body.folder)
    return migration_out(db, migration, admin)


@router.patch("/{migration_id}")
def change(
    body: MigrationChange, migration: MyScan, admin: CurrentAdmin, db: Db
) -> MigrationOut:
    scan.change(db, migration, body.model_dump(include=body.model_fields_set))
    return migration_out(db, migration, admin)


@router.delete("/{migration_id}", status_code=status.HTTP_204_NO_CONTENT)
def forget(migration: AnyMigration, db: Db) -> None:
    """Drop the scan. Any Admin can, so that nobody's keeps the others from
    starting one."""
    if migration.watched:
        raise NotAllowed("The Watched folder's music comes in by itself.")
    check_scanning(migration)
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
    scan.add_files(db, migration, [f.model_dump() for f in body.files], body.gone)


@uploads.post("/{migration_id}/library", status_code=status.HTTP_204_NO_CONTENT)
def add_library(
    file: Annotated[UploadFile, File()],
    path: Annotated[str, Form()],
    modified: Annotated[int, Form()],
    migration: MyScan,
    db: Db,
) -> None:
    """The library file in the folder. A new one takes the place of the old."""
    scan.add_library(db, migration, path, modified, file.file.read())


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
    sending.begin(db, settings, storage, worker, migration)
    return migration_out(db, migration, admin)


@router.get("/{migration_id}/songs")
def songs_to_send(migration: MyMigration, db: Db) -> SongsToSend:
    """What hasn't arrived yet."""
    return SongsToSend(songs=sending.songs_to_send(db, migration))


def _get_song(song_id: int, migration: MyMigration, db: Db) -> MigrationSong:
    return sending.waited_for(db, migration, song_id)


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
    picture = cover_bytes(cover) if cover else b""
    problem = sending.receive(
        db, storage, worker, migration, song, file.file, sha256, picture
    )
    return Received(problem=problem)


@router.post("/{migration_id}/songs/{song_id}/skip")
def skip(body: Skip, song: WaitedFor, db: Db, worker: WorkerDep) -> Received:
    """Go on without a song that the page can't send, so that the rest of its
    Album can come in."""
    return Received(problem=sending.skip(db, worker, song, body.reason))


@router.post("/{migration_id}/stop")
def stop(
    body: Stop, migration: AnyMigration, admin: CurrentAdmin, db: Db, worker: WorkerDep
) -> MigrationOut:
    """End a Migration early. Any Admin can, so that nobody's keeps the others
    from starting one. A job does it, after Albums that are being put in place."""
    sending.stop(db, worker, migration, keep=body.keep)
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
