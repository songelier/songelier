"""The Watched folder (ADR-0012): a folder that another program fills with music,
such as Lidarr, which Songelier only reads.

Every few minutes, and whenever that program asks, a job looks through it for
files that are new or have changed. Those come in as a round: a Migration
without a Member that the server runs itself, reading the tags where the page
would and copying the files where the page would send them. A song whose file
the program replaced with a better one gets that file.
"""

import dataclasses
import logging
import os
import shutil
import threading
import time
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path, PurePosixPath

from sqlalchemy import Engine, delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from songelier.errors import NoRoom
from songelier.jobs import JobContext, Worker, handles
from songelier.migration.placing import finish_if_done, put_in_place
from songelier.migration.plan import (
    AUDIOBOOKS,
    VIDEOS,
    Album,
    Plan,
    ScannedFile,
    Song,
)
from songelier.migration.report import staging_name
from songelier.migration.review import plan_out, work_out
from songelier.migration.scan import round_under_way
from songelier.migration.sending import (
    NOT_A_SONG,
    PROBLEMS,
    give_up,
    make_ready,
    remember,
    require_room,
    take_in,
    waits,
)
from songelier.migration.songs_there import SongThere
from songelier.music.tag_warnings import spelling_key
from songelier.music.tracks import columns_of, metadata_of
from songelier.storage.audio_files import (
    IMAGES,
    MAX_IMAGE_BYTES,
    OTHER_AUDIO,
    READABLE_AUDIO,
    TrackMetadata,
    disk_error,
    read_artwork,
    read_metadata,
)
from songelier.storage.files import JUNK, Storage
from songelier.storage.models import (
    Job,
    Member,
    Migration,
    MigrationAlbum,
    MigrationFile,
    MigrationMatch,
    MigrationSong,
    Track,
    WatchedFile,
    utcnow,
)

log = logging.getLogger(__name__)

ROUND = "watched_round"
# A file that changed more recently than this may still be being written. It
# waits for the next round.
SETTLING = timedelta(minutes=2)
# What a round reads, as a Migration's page would: what may be music. Other
# files, such as lyrics and cue sheets, are left alone.
SONGS = READABLE_AUDIO | OTHER_AUDIO | VIDEOS | AUDIOBOOKS | {".m4p"}

# Why a new file doesn't replace the file of the song it is.
EDITED = "Its tags differ from the song's in Songelier."
STILL_THERE = "The file the song came from is still in the folder."
GONE = "It was no longer in the folder."
NOT_IN_COLLECTION = "The song is no longer in the Collection."


def look_now(db: Session, worker: Worker) -> None:
    """Have the Watched folder looked through, unless that is about to happen.
    Rounds that are done are forgotten: their Migrations have the reports."""
    db.execute(delete(Job).where(Job.kind == ROUND, Job.status == "done"))
    queued = select(Job.id).where(Job.kind == ROUND, Job.status == "queued")
    if db.scalar(queued.limit(1)) is None:
        worker.submit(db, ROUND, {}, member_id=None)
    else:
        db.commit()


class Watcher:
    """A thread that has the Watched folder looked through now and then."""

    def __init__(self, engine: Engine, worker: Worker, every: timedelta) -> None:
        self._engine = engine
        self._worker = worker
        self._every = every
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="watcher", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        while True:
            try:
                with Session(self._engine) as db:
                    look_now(db, self._worker)
            except Exception:
                log.exception("Looking at the Watched folder failed")
            if self._stop.wait(self._every.total_seconds()):
                return


@handles(ROUND)
def run_round(context: JobContext) -> None:
    """Go on with the round under way, or start one if there is anything new.
    After a restart, or a round that failed, the next one goes on with it."""
    db, storage = context.db, context.storage
    folder = storage.watched_folder
    if folder is None:
        return
    migration = round_under_way(db) or _start_round(db, storage, folder)
    if migration is not None:
        _go_on(db, storage, folder, migration)


# Looking through the folder


def _files(folder: Path) -> Iterator[tuple[str, os.stat_result]]:
    """The files in the folder that may be music or covers, by their paths in
    it, with what the disk says about them. Hidden ones are left out."""
    for root, folders, names in os.walk(folder):
        folders[:] = [f for f in folders if not f.startswith(".")]
        for name in names:
            if name.startswith(".") or name in JUNK:
                continue
            suffix = PurePosixPath(name).suffix.lower()
            if suffix not in SONGS and suffix not in IMAGES:
                continue
            path = Path(root, name)
            try:
                info = path.stat()
            except FileNotFoundError:  # gone meanwhile
                continue
            yield path.relative_to(folder).as_posix(), info


def _admin(db: Session) -> Member | None:
    """The Admin a round is brought in for: the first who has joined."""
    return db.scalar(
        select(Member)
        .where(Member.admin, Member.password_hash.is_not(None))
        .order_by(Member.id)
        .limit(1)
    )


def _start_round(db: Session, storage: Storage, folder: Path) -> Migration | None:
    """A round, if there is anything new, ready to be brought in."""
    sending = select(Migration.id).where(
        Migration.status.in_(("upload", "stopping")), ~Migration.watched
    )
    if db.scalar(sending.limit(1)) is not None:
        return None  # an Admin's own Migration goes first
    found = dict(_files(folder)) if folder.is_dir() else {}
    if not found:
        # An empty folder is far more likely a share that is away.
        log.warning("The Watched folder %s is empty, or can't be reached", folder)
        return None

    known = {
        path: (size, modified)
        for path, size, modified in db.execute(
            select(WatchedFile.path, WatchedFile.size, WatchedFile.modified)
        )
    }
    gone = [path for path in known if path not in found]
    for start in range(0, len(gone), 500):
        chunk = gone[start : start + 500]
        db.execute(delete(WatchedFile).where(WatchedFile.path.in_(chunk)))
    changed = sorted(
        path
        for path, info in found.items()
        if PurePosixPath(path).suffix.lower() in SONGS
        and known.get(path) != (info.st_size, info.st_mtime_ns)
        and _settled(info)
    )
    if not changed:
        db.commit()
        return None
    admin = _admin(db)
    if admin is None:
        db.commit()
        log.warning(
            "The Watched folder waits for an Admin: music comes in once one has joined"
        )
        return None
    return _bring_in(db, storage, folder, admin, found, changed)


def _settled(info: os.stat_result) -> bool:
    """Whether a file hasn't changed for a while, so that it is all there."""
    return time.time() - info.st_mtime >= SETTLING.total_seconds()


def _bring_in(
    db: Session,
    storage: Storage,
    folder: Path,
    admin: Member,
    found: dict[str, os.stat_result],
    changed: list[str],
) -> Migration | None:
    """Read the tags of the new files, and make the plan of the round."""
    scanned = []
    for path in changed:
        metadata = None
        if PurePosixPath(path).suffix.lower() in READABLE_AUDIO:
            metadata = _read(folder / path)
        scanned.append(ScannedFile(path, found[path].st_size, metadata))
    # Covers next to the new songs, which needn't be new themselves.
    folders = {file.folder for file in scanned}
    scanned += [
        ScannedFile(path, info.st_size)
        for path, info in found.items()
        if PurePosixPath(path).suffix.lower() in IMAGES
        and path.rpartition("/")[0] in folders
    ]

    migration = Migration(
        started_by_id=admin.id,
        member_id=None,
        folder=str(folder.resolve()),
        watched=True,
        scanned_at=utcnow(),
    )
    db.add(migration)
    db.flush()
    db.add_all(
        MigrationFile(
            migration_id=migration.id,
            path=file.path,
            size=file.size,
            modified=found[file.path].st_mtime_ns // 1_000_000,
            tags=file.metadata and dataclasses.asdict(file.metadata),
        )
        for file in scanned
    )
    _seen(db, {path: found[path] for path in changed})

    files, plan = work_out(db, migration)
    albums = sorted(plan.albums, key=lambda a: bool(a.reasons))
    try:
        require_room(storage, albums)
    except NoRoom as error:
        db.rollback()  # so that the next round tries again
        log.warning("The Watched folder's music can't come in: %s", error)
        return None
    migration.plan = plan_out(migration, files, plan).model_dump(mode="json")
    decisions = _upgrades(db, folder, plan)
    remember(db, migration, albums, plan.there, files)  # commits
    for match in db.scalars(
        select(MigrationMatch).where(MigrationMatch.migration_id == migration.id)
    ):
        if match.path in decisions:
            reason = decisions[match.path]
            match.replace, match.not_replaced = reason is None, reason
    db.commit()
    return migration


def _read(path: Path) -> TrackMetadata | None:
    try:
        return read_metadata(path)
    except Exception as error:
        if trouble := disk_error(error):
            raise trouble from error
        log.exception("Reading a song in the Watched folder failed")
        return None


def _seen(db: Session, files: dict[str, os.stat_result]) -> None:
    """Remember files as they are now, so that they aren't brought in again
    until they change."""
    rows = [
        {"path": path, "size": info.st_size, "modified": info.st_mtime_ns}
        for path, info in files.items()
    ]
    new = insert(WatchedFile)
    for start in range(0, len(rows), 500):
        db.execute(
            new.on_conflict_do_update(
                index_elements=["path"],
                set_={"size": new.excluded.size, "modified": new.excluded.modified},
            ),
            rows[start : start + 500],
        )


# Upgrades


def _upgrades(db: Session, folder: Path, plan: Plan) -> dict[str, str | None]:
    """Of the new files that are songs Songelier has already, those that came
    from the Watched folder: by their paths, why their files aren't replaced,
    or None when they are."""
    decisions: dict[str, str | None] = {}
    albums: list[Album] = plan.albums + plan.complete
    for song, there in (pair for album in albums for pair in album.there):
        track = db.get(Track, there.track_id)
        if track is None or not track.watched or track.in_inbox:
            continue
        decisions[song.file.path] = _why_not(folder, song, there, track)
    return decisions


def _why_not(folder: Path, song: Song, there: SongThere, track: Track) -> str | None:
    if not _same_tags(song.metadata, there.metadata):
        return EDITED
    old = track.source_path
    if old and old != song.file.path and (folder / old).exists():
        return STILL_THERE
    return None


def _same_tags(new: TrackMetadata, old: TrackMetadata) -> bool:
    """Whether a new file says it is the same song as one that is there."""

    def said(m: TrackMetadata) -> tuple[object, ...]:
        return (
            m.album.strip().casefold(),
            m.grouping_artist.strip().casefold(),
            m.artist.strip().casefold(),
            m.disc_number or 1,
            m.track_number,
            spelling_key(m.title) or m.title.strip(),
        )

    return said(new) == said(old)


def _replace_files(
    db: Session, storage: Storage, folder: Path, migration: Migration
) -> None:
    """Give songs their new files. Where each goes is saved before it moves,
    so that one cut off by a restart is finished then."""
    matches = db.scalars(
        select(MigrationMatch)
        .where(
            MigrationMatch.migration_id == migration.id,
            MigrationMatch.replace,
            ~MigrationMatch.replaced,
        )
        .order_by(MigrationMatch.id)
    ).all()
    for match in matches:
        track = db.get(Track, match.track_id)
        if track is None or track.in_inbox:
            _not_replaced(db, match, NOT_IN_COLLECTION)
            continue
        suffix = PurePosixPath(match.path).suffix.lower()
        staged = storage.staging(staging_name(migration.id)) / f"new-{match.id}{suffix}"
        if match.target is None:
            problem = _make_new_file(storage, folder, match, track, staged)
            if problem:
                _not_replaced(db, match, problem)
                continue
            written = read_metadata(staged)
            assert written is not None
            fallback = PurePosixPath(match.path).stem
            match.target = storage.replacement_path(
                track.path, written, fallback, suffix
            )
            db.commit()
        if staged.exists():
            storage.put_in_music_folder(staged, match.target)
        _take_new_file(db, storage, match, track)


def _make_new_file(
    storage: Storage, folder: Path, match: MigrationMatch, track: Track, staged: Path
) -> str | None:
    """A copy of the new file, with the song's tags and cover from Songelier.
    Gives why it can't be used, if it can't."""
    source = folder / match.path
    staged.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(source, staged)
    except FileNotFoundError:
        return GONE
    old = storage.music_file(track.path)
    cover = read_artwork(old) if track.has_artwork else None
    picture = cover[0] if cover and len(cover[0]) <= MAX_IMAGE_BYTES else b""
    found = _read(staged)
    if found is None:
        staged.unlink()
        return NOT_A_SONG
    wanted = dataclasses.replace(
        metadata_of(track), seconds=found.seconds, codec=found.codec
    )
    written, problem = make_ready(staged, wanted, picture)
    if written is None:
        staged.unlink(missing_ok=True)
    return problem


def _take_new_file(
    db: Session, storage: Storage, match: MigrationMatch, track: Track
) -> None:
    """Point the song at its new file, then remove the old one."""
    assert match.target is not None
    old, new = track.path, match.target
    written = read_metadata(storage.music_file(new))
    if written is None:
        raise RuntimeError("A new file in the music folder can't be read.")
    for name, value in columns_of(written).items():
        setattr(track, name, value)
    track.path, track.source_path = new, match.path
    track.source_name = PurePosixPath(match.path).name
    match.replaced = True
    db.commit()
    old_file, new_file = storage.music_file(old), storage.music_file(new)
    if old != new and old_file.exists() and not old_file.samefile(new_file):
        storage.delete_from_music_folder(old)
    storage.transcode_cache.forget(track.id)


def _not_replaced(db: Session, match: MigrationMatch, reason: str) -> None:
    match.replace, match.not_replaced = False, reason
    db.commit()


# Bringing the music in


def _go_on(db: Session, storage: Storage, folder: Path, migration: Migration) -> None:
    """Replace files, copy the songs to send, and put each Album in its place
    once it is all here. The last one ends the round."""
    if migration.started_by_id is None:  # that Admin was removed
        admin = _admin(db)
        if admin is None:
            return
        migration.started_by_id = admin.id
        db.commit()
    _replace_files(db, storage, folder, migration)
    waiting = db.scalars(
        select(MigrationSong)
        .join(MigrationAlbum, MigrationAlbum.id == MigrationSong.album_id)
        .where(MigrationAlbum.migration_id == migration.id, waits(MigrationSong))
        .order_by(MigrationSong.id)
    ).all()
    for song in waiting:
        _copy_song(db, storage, folder, migration, song)
    whole = db.scalars(
        select(MigrationAlbum.id)
        .where(
            MigrationAlbum.migration_id == migration.id,
            MigrationAlbum.arrived_at.is_(None),
        )
        .order_by(MigrationAlbum.id)
    ).all()
    for album_id in whole:
        put_in_place(db, storage, album_id)
    finish_if_done(db, storage, migration)


def _copy_song(
    db: Session,
    storage: Storage,
    folder: Path,
    migration: Migration,
    song: MigrationSong,
) -> None:
    source = folder / song.path
    if not source.is_file():
        give_up(db, song, PROBLEMS["gone"])
        return
    picture = b""
    if song.cover:
        cover = folder / song.cover
        try:
            if cover.stat().st_size <= MAX_IMAGE_BYTES:
                picture = cover.read_bytes()
        except FileNotFoundError:
            pass
    take_in(
        db,
        storage,
        migration,
        song,
        lambda path: shutil.copyfile(source, path),
        picture,
    )
