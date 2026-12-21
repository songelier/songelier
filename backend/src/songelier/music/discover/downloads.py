"""Downloading an Album that Discover found into the Member's Inbox, as a job.

The songs its artist allows downloading are fetched one by one, tagged from
what the source says about them, and then Imported like uploaded files
(ADR-0005), with the Album's cover next to them. Tags the source wrote itself,
such as its credits and the licence, are kept.
"""

import copy
import logging
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from songelier.errors import NO_ROOM, NoRoom, NotFound, Refused
from songelier.jobs import JobContext, Worker, handles
from songelier.music.discover import Discover, FoundAlbum, FoundSong
from songelier.music.imports import import_staged, new_result
from songelier.storage.audio_files import TrackMetadata, write_tags
from songelier.storage.files import has_room, safe_file_name
from songelier.storage.models import Job, Member

log = logging.getLogger(__name__)

NOT_ALLOWED = "Its artist doesn't allow downloading it."
COVER_FILES = {"image/jpeg": "cover.jpg", "image/png": "cover.png"}


def start_download(
    db: Session,
    worker: Worker,
    discover: Discover,
    member: Member,
    source_key: str,
    album_id: str,
) -> Job:
    """Start downloading an Album into the Member's Inbox."""
    source = discover.source(source_key)
    album = source.album(album_id)
    if album is None:
        raise NotFound("That Album is gone.")
    if not album.downloadable:
        raise Refused("Its artist doesn't allow downloading this Album.")
    payload = {"source": source.key, "album": album.id, "staging": uuid.uuid4().hex}
    # Which Album it is, for the page, from the start.
    result = new_result() | {
        "source": source.key,
        "album": album.id,
        "title": album.title,
        "fetched": False,
    }
    return worker.submit(db, "discover", payload, member_id=member.id, result=result)


@handles("discover")
def run_download(context: JobContext) -> None:
    """Fetch the songs, then Import them. After a restart it fetches them all
    again, unless that was done, and then carries on with the Import."""
    result = copy.deepcopy(context.job.result or new_result())
    staged = context.storage.staging(context.job.payload["staging"])
    if not result.get("fetched"):
        _fetch(context, staged, result)
    import_staged(context, staged, result)


def _fetch(context: JobContext, staged: Path, result: dict[str, Any]) -> None:
    assert context.discover is not None
    payload = context.job.payload
    source = context.discover.source(payload["source"])
    album = source.album(payload["album"])
    if album is None:
        raise NotFound(f"The Album is gone from {source.name}.")
    folder = staged / "files" / "download"
    folder.mkdir(parents=True, exist_ok=True)
    for left_over in folder.iterdir():  # from before a restart
        left_over.unlink()
    songs = [song for song in album.songs if song.downloadable]
    result["skipped"] = [
        {"name": song.title, "reason": NOT_ALLOWED}
        for song in album.songs
        if not song.downloadable
    ]
    for n, song in enumerate(songs, start=1):
        if not has_room(context.storage.inbox_dir):
            raise NoRoom(NO_ROOM)
        _tag(source.download(song.id, folder), album, song)
        context.progress(n, len(songs), result)
    cover = source.cover(album.id)
    if cover is not None and cover.mime in COVER_FILES:
        (folder / COVER_FILES[cover.mime]).write_bytes(cover.data)
    result["fetched"] = True
    context.progress(0, 0, result)


def _tag(path: Path, album: FoundAlbum, song: FoundSong) -> None:
    """Tag a downloaded song as the source describes it, and name it so."""
    metadata = TrackMetadata(
        title=song.title,
        artist=album.artist,
        album=album.title,
        album_artist=album.artist,
        genre=album.genre,
        year=album.year,
        track_number=song.number or None,
        track_count=len(album.songs),
    )
    fields = {"title", "artist", "album", "album_artist", "track_number", "track_count"}
    # What the source doesn't know is left as the file has it.
    fields |= {name for name in ("genre", "year") if getattr(metadata, name)}
    try:
        write_tags(path, metadata, fields)
    except Exception:
        # The Import says what is wrong with a file it can't read.
        log.exception("Tagging a downloaded song failed")
    name = safe_file_name(f"{song.number:02d} {song.title}{path.suffix}")
    if not (path.parent / name).exists():
        path.rename(path.parent / name)
