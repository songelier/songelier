"""Downloading an Album that Discover found, or one of its songs, into the
Member's Inbox, as a job.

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
    song_id: str | None = None,
) -> Job:
    """Start downloading an Album, or only one of its songs, into the Member's
    Inbox."""
    source = discover.source(source_key)
    album = source.album(album_id)
    if album is None:
        raise NotFound("That Album is gone.")
    payload = {"source": source.key, "album": album.id, "staging": uuid.uuid4().hex}
    # What it is, for the page, from the start.
    result = new_result() | {
        "source": source.key,
        "album": album.id,
        "title": album.title,
        "fetched": False,
    }
    if song_id is None:
        if not album.downloadable:
            raise Refused("Its artist doesn't allow downloading this Album.")
    else:
        song = next((song for song in album.songs if song.id == song_id), None)
        if song is None:
            raise NotFound("That song is gone.")
        if not song.downloadable:
            raise Refused("Its artist doesn't allow downloading this song.")
        payload["song"] = result["song"] = song.id
        result["title"] = song.title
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
    wanted = [
        song
        for song in album.songs
        if payload.get("song") in (None, song.id)  # all, or the one asked for
    ]
    if not wanted:
        raise NotFound(f"The song is gone from {source.name}.")
    songs = [song for song in wanted if song.downloadable]
    result["skipped"] = [
        {"name": song.title, "reason": NOT_ALLOWED}
        for song in wanted
        if not song.downloadable
    ]
    for n, song in enumerate(songs, start=1):
        if not has_room(context.storage.inbox_dir):
            raise NoRoom(NO_ROOM)
        tag_download(source.download(song.id, folder), album, song)
        context.progress(n, len(songs), result)
    cover = source.cover(album.id)
    if cover is not None and cover.mime in COVER_FILES:
        (folder / COVER_FILES[cover.mime]).write_bytes(cover.data)
    result["fetched"] = True
    context.progress(0, 0, result)


def tag_download(path: Path, album: FoundAlbum, song: FoundSong) -> None:
    """Tag a downloaded song as the source describes it, and name it so."""
    metadata = TrackMetadata(
        title=song.title,
        artist=album.artist,
        album=album.title,
        album_artist=album.artist,
        genre=album.genre,
        year=album.year,
        track_number=song.number or None,
        track_count=sum(1 for other in album.songs if other.disc == song.disc),
        disc_number=song.disc,
        disc_count=album.discs,
    )
    fields = {"title", "artist", "album", "album_artist", "track_number", "track_count"}
    fields |= {"disc_number", "disc_count"}
    # What the source doesn't know is left as the file has it.
    fields |= {name for name in ("genre", "year") if getattr(metadata, name)}
    try:
        write_tags(path, metadata, fields)
    except Exception:
        # The Import says what is wrong with a file it can't read.
        log.exception("Tagging a downloaded song failed")
    disc = f"{song.disc}-" if album.discs > 1 else ""
    name = safe_file_name(f"{disc}{song.number:02d} {song.title}{path.suffix}")
    if not (path.parent / name).exists():
        path.rename(path.parent / name)
