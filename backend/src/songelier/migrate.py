"""Migration: an Admin moves a whole music collection in from their computer.

The page on that computer looks through the folder and reads the songs' tags
(frontend/src/migrate), and sends what it finds here in small portions, so
that a closed page loses nothing. The plan is made here (migration_plan.py).
Then the music is sent (migration_upload.py), and a report stays
(migration_report.py).
"""

from datetime import datetime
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
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from songelier.api.auth import require_admin
from songelier.api.uploads import UploadRoute
from songelier.audio_files import TrackMetadata
from songelier.deps import Db
from songelier.itunes_library import LibraryFileError, read_library
from songelier.listening_history import history_of
from songelier.migrated_playlists import own_lists
from songelier.migration_plan import Album, Plan, ScannedFile, make_plan
from songelier.models import (
    Member,
    Migration,
    MigrationAlbum,
    MigrationFile,
    MigrationSong,
    utcnow,
)
from songelier.songs_there import songs_there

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


class AlbumOut(BaseModel):
    key: str
    title: str
    artist: str
    songs: int  # those to send
    there: int = 0  # those that Songelier has already, and aren't sent
    in_inbox: int = 0  # of those, the ones that still wait in an Inbox
    size: int
    reasons: list[str]  # why it is held back, if it is


class FolderOut(BaseModel):
    path: str
    songs: int  # in it and the folders below


class Left(BaseModel):
    reason: str
    names: list[str]


class TidiedOut(BaseModel):
    old: str
    new: str
    songs: int


class RenamedOut(TidiedOut):
    kept: bool  # stays as it was: the Admin switched the correction off


class FixedAlbum(BaseModel):
    album: str
    songs: int


class History(BaseModel):
    """What the library file knows about the songs that come along, or are here
    already."""

    played: int
    rated: int
    marked: int  # loved or disliked
    playlists: list[str]
    smart_playlists: list[str]


class PlanOut(BaseModel):
    songs: int
    size: int
    albums: list[AlbumOut]
    complete_albums: list[AlbumOut] = []  # nothing to send: all there already
    skipped_albums: list[AlbumOut]
    folders: list[FolderOut]
    left_behind: list[Left]
    other_files: int
    tidied: list[TidiedOut]
    names: list[RenamedOut] = []  # artists
    genres_cleared: int
    years: list[FixedAlbum]
    joined: list[FixedAlbum]  # Albums that were split, and the songs brought in
    no_cover: int  # Albums
    no_year: int
    history: History | None


def waits(song: type[MigrationSong]) -> ColumnElement[bool]:
    """Whether a song is still to be sent."""
    return song.inbox_path.is_(None) & song.problem.is_(None)


def _sending(db: Session, migration: Migration) -> Sending:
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
        sending=None if migration.status == "scan" else _sending(db, migration),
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
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This Migration is gone.")
    return migration


AnyMigration = Annotated[Migration, Depends(_get)]


def _get_mine(migration: AnyMigration, admin: CurrentAdmin) -> Migration:
    if migration.started_by_id != admin.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Only the Admin who started this Migration can go on with it.",
        )
    return migration


MyMigration = Annotated[Migration, Depends(_get_mine)]

BEGUN = "The music of this Migration is being sent already."


def _get_scan(migration: MyMigration) -> Migration:
    if migration.status != "scan":
        raise HTTPException(status.HTTP_409_CONFLICT, BEGUN)
    return migration


# One that can still be scanned and changed.
MyScan = Annotated[Migration, Depends(_get_scan)]


def _check_member(db: Session, member_id: int | None) -> None:
    if member_id is not None and db.get(Member, member_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "There is no such Member.")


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
        raise HTTPException(
            status.HTTP_409_CONFLICT, "There is a Migration under way already."
        )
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
        raise HTTPException(status.HTTP_409_CONFLICT, BEGUN)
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
    try:
        migration.library = read_library(data)
    except LibraryFileError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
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


def work_out(db: Session, migration: Migration) -> tuple[list[ScannedFile], Plan]:
    """The files the scan found, and the plan made of them."""
    rows = db.execute(
        select(
            MigrationFile.path,
            MigrationFile.size,
            MigrationFile.tags,
            MigrationFile.has_video,
        ).where(MigrationFile.migration_id == migration.id)
    )
    files = [
        ScannedFile(path, size, TrackMetadata(**tags) if tags else None, has_video)
        for path, size, tags, has_video in rows
    ]
    made = make_plan(
        files,
        migration.library,
        migration.skip_folders,
        migration.skip_albums,
        songs_there(db, migration.keep_names),
    )
    return files, made


def plan_out(migration: Migration, files: list[ScannedFile], made: Plan) -> PlanOut:
    def albums(some: list[Album]) -> list[AlbumOut]:
        return [
            AlbumOut(
                key=a.key,
                title=a.title,
                artist=a.artist,
                songs=len(a.songs),
                there=len(a.there),
                in_inbox=sum(is_it.in_inbox for _, is_it in a.there),
                size=a.size,
                reasons=a.reasons,
            )
            for a in some
        ]

    fixes, library = made.fixes, migration.library
    new_albums = [a for a in made.albums if not a.there]
    return PlanOut(
        songs=len(made.songs),
        size=sum(a.size for a in made.albums),
        albums=albums(made.albums),
        complete_albums=albums(made.complete),
        skipped_albums=albums(made.left_out),
        folders=_folders(files),
        left_behind=[Left(reason=r, names=n) for r, n in made.left_behind.items()],
        other_files=migration.other_files,
        tidied=[
            TidiedOut(old=old, new=new, songs=n)
            for (old, new), n in sorted(fixes.tidied.items())
        ],
        names=[
            RenamedOut(old=old, new=new, songs=n, kept=kept)
            for (old, new), n, kept in sorted(
                [(*item, False) for item in fixes.names.items()]
                + [(*item, True) for item in fixes.names_kept.items()],
                key=lambda row: (row[0][1].lower(), row[0][0]),
            )
        ],
        genres_cleared=fixes.genres_cleared,
        years=[FixedAlbum(album=a, songs=n) for a, n in sorted(fixes.years.items())],
        joined=[FixedAlbum(album=a, songs=n) for a, n in sorted(fixes.joined.items())],
        no_cover=sum(
            not any(s.metadata.has_artwork for s in a.songs) for a in new_albums
        ),
        no_year=sum(not any(s.metadata.year for s in a.songs) for a in new_albums),
        history=_history(library, made) if library else None,
    )


def _folders(files: list[ScannedFile]) -> list[FolderOut]:
    """Every folder with songs in or below it."""
    counts: dict[str, int] = {}
    for file in files:
        if file.metadata is None:
            continue
        folder = file.folder
        while folder:
            counts[folder] = counts.get(folder, 0) + 1
            folder = folder.rpartition("/")[0]
    return [FolderOut(path=p, songs=n) for p, n in sorted(counts.items())]


def _history(library: dict[str, Any], made: Plan) -> History:
    coming = made.songs + [song for song, _ in made.there]
    songs = [history_of(s.entries) for s in coming]
    return History(
        played=sum(bool(s.plays) for s in songs),
        rated=sum(bool(s.rating) for s in songs),
        marked=sum(bool(s.mark) for s in songs),
        playlists=[p["name"] for p in own_lists(library)],
        smart_playlists=[p["name"] for p in library["playlists"] if p["smart"]],
    )
