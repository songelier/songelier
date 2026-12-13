"""The library file iTunes and Apple's Music app can export ("Library.xml"):
its songs and playlists, and which files in a folder the songs are.
"""

import plistlib
import unicodedata
import urllib.parse
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any
from xml.parsers.expat import ExpatError

from songelier.errors import Refused
from songelier.storage.audio_files import TrackMetadata

# What is kept of each song. The rest, such as skip counts, isn't used.
SONG_FIELDS = (
    *("Track ID", "Persistent ID", "Track Type", "Location"),
    *("Name", "Artist", "Album", "Album Artist", "Genre", "Year", "Compilation"),
    *("Track Number", "Track Count", "Disc Number", "Disc Count"),
    *("Podcast", "Has Video", "Music Video", "TV Show", "Movie", "Protected"),
    *("Play Count", "Play Date UTC", "Date Added"),
    *("Rating", "Rating Computed", "Loved", "Favorited", "Disliked"),
)


class LibraryFileError(Refused):
    """The file isn't a library, worded for the Admin."""


def _plain(value: Any) -> Any:
    return value.isoformat() if isinstance(value, datetime) else value


def read_library(data: bytes) -> dict[str, Any]:
    """The songs and playlists in a library file, as plain JSON."""
    try:
        library = plistlib.loads(data)
        songs = [
            {name: _plain(song[name]) for name in SONG_FIELDS if name in song}
            for song in library["Tracks"].values()
        ]
        playlists = [
            {
                "id": playlist.get("Playlist Persistent ID", ""),
                "name": str(playlist.get("Name", "")),
                "smart": "Smart Info" in playlist,
                "songs": [i["Track ID"] for i in playlist.get("Playlist Items", [])],
            }
            for playlist in library.get("Playlists", [])
            # The whole library, the ones for a kind (Music, Podcasts ...) and
            # folders aren't the person's own lists of songs.
            if not any(
                playlist.get(k) for k in ("Master", "Distinguished Kind", "Folder")
            )
        ]
    except (
        plistlib.InvalidFileException,
        ExpatError,
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        raise LibraryFileError("This isn't an iTunes or Music library file.") from error
    return {"songs": songs, "playlists": playlists}


def metadata_from(song: Mapping[str, Any], file: TrackMetadata) -> TrackMetadata:
    """The song's tags as the library has them, which is what the person saw
    and put right there. Length, format and cover are the file's own."""

    def text(key: str) -> str:
        value = song.get(key, "")
        return value.strip() if isinstance(value, str) else ""

    def number(key: str, most: int = 999) -> int | None:
        value = song.get(key)
        return value if isinstance(value, int) and 0 < value <= most else None

    return TrackMetadata(
        title=text("Name"),
        artist=text("Artist"),
        album=text("Album"),
        album_artist=text("Album Artist"),
        genre=text("Genre"),
        year=number("Year", 9999),
        track_number=number("Track Number"),
        track_count=number("Track Count"),
        disc_number=number("Disc Number"),
        disc_count=number("Disc Count"),
        compilation=bool(song.get("Compilation")),
        has_artwork=file.has_artwork,
        seconds=file.seconds,
        codec=file.codec,
    )


def location(song: Mapping[str, Any]) -> str:
    """Where the song's file was, on the computer the library is from."""
    value = song.get("Location", "")
    return urllib.parse.unquote(urllib.parse.urlsplit(str(value)).path)


def song_id(song: Mapping[str, Any]) -> str:
    """What tells the song apart in this library, also when it is saved again."""
    return str(song.get("Persistent ID") or location(song))


def described(song: Mapping[str, Any]) -> str:
    """The song by its names."""
    names = (str(song.get(k, "")).strip() for k in ("Artist", "Album", "Name"))
    return ": ".join(n for n in names if n) or "A song without a name"


def _parts(path: str) -> list[str]:
    """A path for comparing. Disks differ in how they write accents, and most
    don't tell capitals apart."""
    return unicodedata.normalize("NFC", path).casefold().strip("/").split("/")


def find_files(
    songs: Iterable[Mapping[str, Any]], titles: Mapping[str, str]
) -> dict[str, list[Mapping[str, Any]]]:
    """Which song each file is, by the file's path in the folder. A library can
    have the same file more than once.

    The folder may have moved since the library was saved, so paths are
    compared from the end: the file with the most folders in common is it. A
    file that was moved by itself is found by its name, if it is the only one
    with that name and says it is that song. `titles` are the files with the
    titles in their own tags.
    """
    by_name: dict[str, list[tuple[str, list[str]]]] = defaultdict(list)
    for path in titles:
        parts = _parts(path)
        by_name[parts[-1]].append((path, parts))

    found: dict[str, list[Mapping[str, Any]]] = {}
    moved: list[tuple[Mapping[str, Any], str]] = []
    for song in songs:
        where = _parts(location(song))
        best = [(_in_common(where, p), path) for path, p in by_name.get(where[-1], [])]
        most = max((n for n, _ in best), default=0)
        closest = [path for n, path in best if n == most]
        if most > 1 and len(closest) == 1:
            found.setdefault(closest[0], []).append(song)
        elif best:
            moved.append((song, where[-1]))
    for song, name in moved:
        left = [path for path, _ in by_name[name] if path not in found]
        if len(left) == 1 and _same(titles[left[0]], song.get("Name", "")):
            found[left[0]] = [song]
    return found


def _in_common(a: list[str], b: list[str]) -> int:
    """How many parts two paths share, from the end."""
    count = 0
    for x, y in zip(reversed(a), reversed(b), strict=False):
        if x != y:
            break
        count += 1
    return count


def _same(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()
