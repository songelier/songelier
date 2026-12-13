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
import logging
import shutil
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.orm import Session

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
from songelier.errors import Conflict, NoRoom
from songelier.jobs import Worker
from songelier.migration.listening_history import history_of
from songelier.migration.plan import Album, ScannedFile, Song
from songelier.migration.songs_there import SongThere
from songelier.models import Migration, MigrationAlbum, MigrationMatch, MigrationSong
from songelier.storage import KEEP_FREE, Storage

log = logging.getLogger(__name__)

BEGUN = "The music of this Migration is being sent already."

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


def settle(db: Session, song_id: int, **values: object) -> bool:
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


# Those of an Album, in a query of Albums.
waiting_songs = select(MigrationSong.id).where(
    MigrationSong.album_id == MigrationAlbum.id, waits(MigrationSong)
)


def put_in_place_if_whole(db: Session, worker: Worker, album_id: int) -> None:
    waiting = select(MigrationSong.id).where(
        MigrationSong.album_id == album_id, waits(MigrationSong)
    )
    if db.scalar(waiting.limit(1)) is None:
        put_in_place(db, worker, album_id)


def put_in_place(db: Session, worker: Worker, album_id: int) -> None:
    worker.submit(db, "migration_album", {"album_id": album_id}, member_id=None)
