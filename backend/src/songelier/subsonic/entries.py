"""Albums and songs as phone apps see them, and the ids they go by.

There are two music folders, My Library and the Collection; a request
without one means My Library. Ids are opaque strings with a prefix per kind:
`tr-<id>` for a Track, and for Albums and artists the folder and the app's
own key, `al-<folder>-<key>` and `ar-<folder>-<key>`, because `getArtist` and
`getAlbum` take no folder and must still answer from the one the phone app
was browsing. Everything is answered from the same lists as the web app, so
Inbox Tracks are never reachable.
"""

import base64
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from songelier.music.track_lists import (
    AlbumRow,
    Scope,
    TrackRow,
)
from songelier.storage.audio_files import AUDIO_TYPES
from songelier.storage.models import Track
from songelier.subsonic.protocol import (
    GENERIC,
    NOT_FOUND,
    Call,
    SubsonicError,
    whole_number,
)

MY_LIBRARY = 1
COLLECTION = 2
FOLDERS = {MY_LIBRARY: "My Library", COLLECTION: "Collection"}
# Larger than any family's Collection: some of the protocol's lists are not
# paged. Those that are give at most MOST at a time.
EVERYTHING = 1_000_000
MOST = 500


def when(moment: datetime) -> str:
    """A stored (naive UTC) time, as the protocol's ISO 8601."""
    return moment.replace(microsecond=0).isoformat() + "Z"


def _encode(key: str) -> str:
    return base64.urlsafe_b64encode(key.encode()).decode().rstrip("=")


def _decode(text: str) -> str:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)).decode()


def track_id(track: int) -> str:
    return f"tr-{track}"


def album_id(folder: int, key: str) -> str:
    return f"al-{folder}-{_encode(key)}"


def artist_id(folder: int, key: str) -> str:
    return f"ar-{folder}-{_encode(key)}"


def keyed_id(value: str, kind: str) -> tuple[int, str] | None:
    """The folder and key in an Album's or artist's id; None if it isn't one."""
    parts = value.split("-", 2)
    if len(parts) != 3 or parts[0] != kind or parts[1] not in ("1", "2"):
        return None
    try:
        return int(parts[1]), _decode(parts[2])
    except ValueError:  # not base64, or not text
        return None


def track_number(value: str) -> int | None:
    kind, _, number = value.partition("-")
    return whole_number(number) if kind == "tr" else None


def list_scope(folder: int, **narrowed: Any) -> Scope:
    return Scope(library_only=folder == MY_LIBRARY, **narrowed)


def number_param(call: Call, name: str, default: int, most: int = MOST) -> int:
    """A whole-number parameter, at most `most`; the default if not given."""
    value = call.params.get(name, "")
    if not value:
        return default
    number = whole_number(value)
    if number is None:
        raise SubsonicError(GENERIC, f"{name} must be a whole number.")
    return min(number, most)


def year_param(call: Call, name: str) -> int | None:
    value = call.params.get(name)
    return number_param(call, name, 0, most=9999) if value else None


def music_folder(call: Call) -> int:
    """The music folder asked for; My Library when none is."""
    value = call.params.get("musicFolderId")
    if not value:
        return MY_LIBRARY
    if value not in ("1", "2"):
        raise SubsonicError(NOT_FOUND, "There's no such music folder.")
    return int(value)


def album_entry(folder: int, row: AlbumRow) -> dict[str, Any]:
    album: dict[str, Any] = {
        "id": album_id(folder, row.key),
        "name": row.title,
        "artist": row.artist,
        "artistId": artist_id(folder, row.artist_key),
        "songCount": row.songs,
        "duration": round(row.seconds),
        "created": when(row.imported_at),
        "isCompilation": row.compilation,
    }
    if row.year:
        album["year"] = row.year
    if row.artwork_track_id:
        album["coverArt"] = track_id(row.artwork_track_id)
    if row.plays:
        album["playCount"] = row.plays
    if row.last_played:
        album["played"] = when(row.last_played)
    return album


def album_folder(folder: int, row: AlbumRow) -> dict[str, Any]:
    """An Album as a folder, for the older folder-style methods."""
    album = album_entry(folder, row)
    entry = {
        "id": album["id"],
        "parent": album["artistId"],
        "isDir": True,
        "title": row.title,
        "album": row.title,
        "artist": row.artist,
        "created": album["created"],
    }
    entry.update({k: album[k] for k in ("year", "coverArt", "playCount") if k in album})
    return entry


def song_entries(call: Call, folder: int, rows: list[TrackRow]) -> list[dict[str, Any]]:
    ids = [row.id for row in rows]
    paths = {
        number: path
        for number, path in call.db.execute(
            select(Track.id, Track.path).where(Track.id.in_(ids))
        )
    }
    return [_song(folder, row, Path(paths[row.id]).suffix.lower()) for row in rows]


def _song(folder: int, row: TrackRow, suffix: str) -> dict[str, Any]:
    album = album_id(folder, row.album_key)
    song: dict[str, Any] = {
        "id": track_id(row.id),
        "parent": album,
        "isDir": False,
        "title": row.title,
        "album": row.album,
        "artist": row.artist,
        "duration": round(row.seconds),
        "suffix": suffix.lstrip("."),
        "contentType": AUDIO_TYPES.get(suffix, "application/octet-stream"),
        "created": when(row.imported_at),
        "albumId": album,
        # Artists are album artists, as in the web app; the key's second part.
        "artistId": artist_id(folder, row.album_key.partition("\x1f")[2]),
        "type": "music",
        "mediaType": "song",
        "isVideo": False,
        "playCount": row.plays,
    }
    optional = {
        "track": row.track_number,
        "discNumber": row.disc_number,
        "year": row.year,
        "genre": row.genre,
        "played": when(row.last_played) if row.last_played else None,
        "coverArt": track_id(row.id) if row.has_artwork else None,
        "userRating": row.rating or None,
        "starred": when(row.added_at) if row.mark == "loved" and row.added_at else None,
    }
    song.update({name: value for name, value in optional.items() if value})
    return song
