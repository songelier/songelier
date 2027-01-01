"""Putting what has arrived in its place, an Album at a time, and ending a
Migration. These are jobs, so they go on after a restart."""

from pathlib import PurePosixPath

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from songelier.jobs import JobContext, handles
from songelier.migration.report import finish
from songelier.music.listening_history import SongHistory, add_with_history
from songelier.music.tracks import columns_of, delete_tracks
from songelier.storage.audio_files import TrackMetadata
from songelier.storage.files import Storage
from songelier.storage.models import (
    Migration,
    MigrationAlbum,
    MigrationSong,
    Track,
    WaitingHistory,
    utcnow,
)


@handles("migration_album")
def run_put_in_place(context: JobContext) -> None:
    """Move an Album that is all here into the music folder, or into the
    Admin's Inbox if it is held back, then add all its songs to the Collection
    or the Inbox at once. The last Album ends the Migration.

    It can run twice, after a restart or when the Admin tries again.
    """
    put_in_place(context.db, context.storage, context.job.payload["album_id"])


def put_in_place(db: Session, storage: Storage, album_id: int) -> None:
    """What the job does, also for a round of the Watched folder, which does
    it itself."""
    album = db.get(MigrationAlbum, album_id)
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
    finish_if_done(db, storage, migration)


def not_arrived(migration: Migration) -> Select[int]:
    return (
        select(MigrationAlbum.id)
        .where(
            MigrationAlbum.migration_id == migration.id,
            MigrationAlbum.arrived_at.is_(None),
        )
        .limit(1)
    )


def finish_if_done(db: Session, storage: Storage, migration: Migration) -> None:
    if migration.status == "upload" and db.scalar(not_arrived(migration)) is None:
        finish(db, storage, migration)


@handles("migration_finish")
def run_finish(context: JobContext) -> None:
    """End a Migration that has nothing left to send, or never had."""
    migration = context.db.get_one(Migration, context.job.payload["migration_id"])
    finish_if_done(context.db, context.storage, migration)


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
            **columns_of(metadata),
            path=song.target,
            source_name=PurePosixPath(song.path).name,
            in_inbox=album.held,
            imported_by_id=migration.started_by_id,
            imported_at=now if album.held else history.added_at or now,
            migration_id=migration.id if album.held else None,
            source_path=song.path,
            watched=migration.watched,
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
