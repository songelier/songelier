"""Browsing and playing over OpenSubsonic: music folders, artists, Albums,
songs, cover art and streams (ADR-0007).

There are two music folders, My Library and the Collection; a request
without one means My Library. Ids are opaque strings with a prefix per kind:
`tr-<id>` for a Track, and for Albums and artists the folder and the app's
own key, `al-<folder>-<key>` and `ar-<folder>-<key>`, because `getArtist` and
`getAlbum` take no folder and must still answer from the one the phone app
was browsing. Everything is answered from the same lists as the web app, so
Inbox Tracks are never reachable.
"""

import base64
import io
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import Response, status
from PIL import Image
from sqlalchemy import select

from songelier.ffmpeg import TranscodeBusy, TranscodeError
from songelier.inbox import get_storage
from songelier.models import Track
from songelier.storage import CONVERSIONS, read_artwork
from songelier.stream import AUDIO_TYPES, audio_response, collection_track
from songelier.subsonic import (
    GENERIC,
    NOT_FOUND,
    Call,
    SubsonicError,
    method,
    whole_number,
)
from songelier.track_lists import (
    AlbumOrder,
    AlbumRow,
    Scope,
    TrackRow,
    album_page,
    artist_page,
    genres,
    random_tracks,
    track_page,
    tracks_by_id,
)

logger = logging.getLogger(__name__)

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


def _keyed_id(value: str, kind: str) -> tuple[int, str] | None:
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


def _year(call: Call, name: str) -> int | None:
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


def _album(folder: int, row: AlbumRow) -> dict[str, Any]:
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


def _album_folder(folder: int, row: AlbumRow) -> dict[str, Any]:
    """An Album as a folder, for the older folder-style methods."""
    album = _album(folder, row)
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


@method("getMusicFolders")
def get_music_folders(call: Call) -> dict[str, Any]:
    folders = [{"id": id_, "name": name} for id_, name in FOLDERS.items()]
    return {"musicFolders": {"musicFolder": folders}}


def _artist_index(call: Call, folder: int) -> list[dict[str, Any]]:
    """Album artists, under the first letter of their name."""
    page = artist_page(call.db, call.me, list_scope(folder), offset=0, limit=EVERYTHING)
    index: dict[str, list[dict[str, Any]]] = {}
    for artist in page.artists:
        letter = artist.name[:1].upper()
        index.setdefault(letter if letter.isalpha() else "#", []).append(
            {
                "id": artist_id(folder, artist.key),
                "name": artist.name,
                "albumCount": artist.albums,
            }
        )
    return [{"name": name, "artist": found} for name, found in index.items()]


@method("getArtists")
def get_artists(call: Call) -> dict[str, Any]:
    index = _artist_index(call, music_folder(call))
    return {"artists": {"ignoredArticles": "", "index": index}}


@method("getIndexes")
def get_indexes(call: Call) -> dict[str, Any]:
    """The folder-style artist list. It always counts as changed, so phone
    apps never keep an old one."""
    index = _artist_index(call, music_folder(call))
    for letter in index:
        for artist in letter["artist"]:
            del artist["albumCount"]
    return {
        "indexes": {
            "ignoredArticles": "",
            "lastModified": int(time.time() * 1000),
            "index": index,
        }
    }


def _required_id(call: Call, kind: str, what: str) -> tuple[int, str]:
    keyed = _keyed_id(call.require("id"), kind)
    if keyed is None:
        raise SubsonicError(NOT_FOUND, f"There's no such {what}.")
    return keyed


@method("getArtist")
def get_artist(call: Call) -> dict[str, Any]:
    """An artist and their Albums, in the folder the id was made in."""
    folder, key = _required_id(call, "ar", "artist")
    scope = list_scope(folder, artist=key)
    albums = album_page(call.db, call.me, scope, offset=0, limit=EVERYTHING).albums
    if not albums:
        raise SubsonicError(NOT_FOUND, "There's no such artist.")
    return {
        "artist": {
            "id": artist_id(folder, key),
            "name": albums[0].artist,
            "albumCount": len(albums),
            "album": [_album(folder, a) for a in albums],
        }
    }


def _album_and_songs(
    call: Call, folder: int, key: str
) -> tuple[AlbumRow, list[TrackRow]] | None:
    """An Album and its songs in track order, in a folder: in My Library,
    only the songs in the Member's Library. None if it has none there."""
    scope = list_scope(folder, album=key)
    albums = album_page(call.db, call.me, scope, offset=0, limit=1).albums
    if not albums:
        return None
    page = track_page(
        call.db,
        call.me,
        scope,
        sort=None,
        descending=False,
        offset=0,
        limit=EVERYTHING,
    )
    return albums[0], page.tracks


@method("getAlbum")
def get_album(call: Call) -> dict[str, Any]:
    """An Album and its songs, in the folder the id was made in."""
    folder, key = _required_id(call, "al", "album")
    found = _album_and_songs(call, folder, key)
    if found is None:
        raise SubsonicError(NOT_FOUND, "There's no such album.")
    album, songs = found
    return {
        "album": {**_album(folder, album), "song": song_entries(call, folder, songs)}
    }


@method("getMusicDirectory")
def get_music_directory(call: Call) -> dict[str, Any]:
    """The folder-style view: an artist's folder holds their Albums, an
    Album's folder its songs."""
    value = call.require("id")
    if artist := _keyed_id(value, "ar"):
        folder, key = artist
        scope = list_scope(folder, artist=key)
        albums = album_page(call.db, call.me, scope, offset=0, limit=EVERYTHING).albums
        if albums:
            return {
                "directory": {
                    "id": value,
                    "name": albums[0].artist,
                    "child": [_album_folder(folder, a) for a in albums],
                }
            }
    elif (album := _keyed_id(value, "al")) and (
        found := _album_and_songs(call, *album)
    ):
        folder = album[0]
        row, songs = found
        return {
            "directory": {
                "id": value,
                "parent": artist_id(folder, row.artist_key),
                "name": row.title,
                "child": song_entries(call, folder, songs),
            }
        }
    raise SubsonicError(NOT_FOUND, "There's no such folder.")


@method("getSong")
def get_song(call: Call) -> dict[str, Any]:
    """A song of the Collection. Its Album and artist are those in My Library
    if the song is there, else in the Collection."""
    number = track_number(call.require("id"))
    rows = tracks_by_id(call.db, call.me, [number]) if number else []
    if not rows:
        raise SubsonicError(NOT_FOUND, "There's no such song.")
    folder = MY_LIBRARY if rows[0].in_library else COLLECTION
    return {"song": song_entries(call, folder, rows)[0]}


def _cover_track(call: Call, value: str) -> Track | None:
    """The Track whose artwork a cover art id shows: a song's own, or an
    Album's first song with artwork."""
    number = track_number(value)
    keyed = _keyed_id(value, "al")
    if keyed:
        folder, key = keyed
        scope = list_scope(folder, album=key)
        albums = album_page(call.db, call.me, scope, offset=0, limit=1).albums
        number = albums[0].artwork_track_id if albums else None
    track = collection_track(call.db, number) if number else None
    return track if track and track.has_artwork else None


def _resized(data: bytes, media_type: str, size: int) -> tuple[bytes, str]:
    """The picture fitted within size x size, never made larger. JPEG stays
    JPEG and PNG stays PNG; a picture Pillow can't read is left as it is."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            if max(image.size) <= size:
                return data, media_type
            png = image.format == "PNG"
            image.thumbnail((size, size))
            if not png and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            out = io.BytesIO()
            image.save(out, "PNG" if png else "JPEG", quality=85)
    except OSError, Image.DecompressionBombError:
        return data, media_type
    return out.getvalue(), "image/png" if png else "image/jpeg"


@method("getCoverArt")
def get_cover_art(call: Call) -> dict[str, Any] | Response:
    """A song's or an Album's embedded artwork, at the size asked for, if
    smaller. Phone apps keep it, checking back with the ETag, as the browser
    does; the ETag comes from the file, so a new cover shows at once."""
    track = _cover_track(call, call.require("id"))
    size = call.params.get("size", "")
    if track is None:
        raise SubsonicError(NOT_FOUND, "There's no cover art for this.")
    path = get_storage(call.request).music_file(track.path)
    info = path.stat()
    headers = {
        "Cache-Control": "private, no-cache",
        "ETag": f'"{info.st_mtime_ns:x}-{info.st_size:x}-{size}"',
    }
    if call.request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    found = read_artwork(path)
    if found is None:
        raise SubsonicError(NOT_FOUND, "There's no cover art for this.")
    data, media_type = found
    if pixels := whole_number(size):
        data, media_type = _resized(data, media_type, pixels)
    return Response(data, media_type=media_type, headers=headers)


def _song_file(call: Call) -> tuple[Track, Path]:
    number = track_number(call.require("id"))
    track = collection_track(call.db, number) if number else None
    if track is None:
        raise SubsonicError(NOT_FOUND, "There's no such song.")
    return track, get_storage(call.request).music_file(track.path)


# The bitrates smaller copies are made at, in kbps. A request is rounded down
# to one, so the cache holds a few sizes rather than every number asked for.
BITRATES = (32, 48, 64, 96, 128, 160, 192, 256, 320)
# For a song asked for in another format, without a bitrate.
OTHER_FORMAT_KBPS = 192


def _smaller(call: Call, track: Track, path: Path) -> tuple[str, int] | None:
    """The format and bitrate to convert a song to, or None for the original.
    A copy is made when the phone asks for less than the original's bitrate
    (`maxBitRate`, in kbps) or for another format (`format`); in MP3 unless
    another format is asked for, as Subsonic servers do. `format=raw` always
    means the original."""
    asked = call.params.get("format", "").lower()
    if asked == "raw":
        return None
    asked = "aac" if asked == "m4a" else asked
    format = asked if asked in CONVERSIONS else ""
    most = whole_number(call.params.get("maxBitRate", "")) or 0
    original = path.stat().st_size * 8 / 1000 / max(track.seconds, 1)
    smaller = 0 < most < original
    other = format not in ("", track.codec)
    if not smaller and not other:
        return None
    kbps = most if smaller else min(OTHER_FORMAT_KBPS, original)
    return format or "mp3", max([b for b in BITRATES if b <= kbps], default=32)


@method("stream")
def stream(call: Call) -> dict[str, Any] | Response:
    """A song's original file, with Range support, through the web player's
    code; or a smaller copy, for a phone on mobile data (see `_smaller`),
    converted on first play and kept in the transcode cache. Apple Lossless
    is sent as it is: iPhones play it, and the FLAC version exists only for
    browsers."""
    track, path = _song_file(call)
    smaller = _smaller(call, track, path)
    if smaller is not None:
        storage = get_storage(call.request)
        try:
            path = storage.smaller_version(track.id, track.path, track.codec, *smaller)
        except TranscodeBusy as error:
            raise SubsonicError(
                GENERIC, "The server is busy converting songs. Try again in a moment."
            ) from error
        except TranscodeError as error:
            logger.warning("Converting Track %s failed: %s", track.id, error)
            raise SubsonicError(GENERIC, "Couldn't convert this song.") from error
    return audio_response(path)


@method("download")
def download(call: Call) -> dict[str, Any] | Response:
    """A song's original file, for listening offline: never a smaller copy."""
    return audio_response(_song_file(call)[1])


# Album lists, search, random songs and genres.

# The protocol's album list types, as the app's Album orders.
ALBUM_LISTS: dict[str, AlbumOrder] = {
    "random": "random",
    "newest": "newest",
    "highest": "highest",
    "frequent": "frequent",
    "recent": "recent",
    "alphabeticalByName": "title",
    "alphabeticalByArtist": "artist",
    "starred": "loved",
    "byYear": "year",
    "byGenre": "artist",
}


def _album_list(call: Call) -> tuple[int, list[AlbumRow]]:
    """The folder and a page of Albums of the list type asked for. "starred"
    means Albums with a song the Member loves, since Albums aren't loved."""
    folder = music_folder(call)
    kind = call.require("type")
    if kind not in ALBUM_LISTS:
        raise SubsonicError(GENERIC, f"{kind} isn't a type of album list.")
    order = ALBUM_LISTS[kind]
    narrowed: dict[str, Any] = {}
    if kind == "byYear":
        call.require("fromYear")
        call.require("toYear")
        first = number_param(call, "fromYear", 0, most=9999)
        last = number_param(call, "toYear", 0, most=9999)
        narrowed = {"from_year": min(first, last), "to_year": max(first, last)}
        order = "year_descending" if first > last else "year"
    elif kind == "byGenre":
        narrowed = {"genre": call.require("genre")}
    page = album_page(
        call.db,
        call.me,
        list_scope(folder, **narrowed),
        offset=number_param(call, "offset", 0, EVERYTHING),
        limit=number_param(call, "size", 10),
        order=order,
    )
    return folder, page.albums


@method("getAlbumList2")
def get_album_list2(call: Call) -> dict[str, Any]:
    folder, albums = _album_list(call)
    return {"albumList2": {"album": [_album(folder, a) for a in albums]}}


@method("getAlbumList")
def get_album_list(call: Call) -> dict[str, Any]:
    folder, albums = _album_list(call)
    return {"albumList": {"album": [_album_folder(folder, a) for a in albums]}}


@method("search3")
def search3(call: Call) -> dict[str, Any]:
    """Artists, Albums and songs matching every word, as the web app's search
    finds them. An empty query finds everything, which phone apps use to
    page through a whole folder."""
    folder = music_folder(call)
    query = call.params.get("query", "").strip().strip('"')
    scope = list_scope(folder, search=query or None)
    artists = artist_page(
        call.db,
        call.me,
        scope,
        offset=number_param(call, "artistOffset", 0, EVERYTHING),
        limit=number_param(call, "artistCount", 20),
    ).artists
    albums = album_page(
        call.db,
        call.me,
        scope,
        offset=number_param(call, "albumOffset", 0, EVERYTHING),
        limit=number_param(call, "albumCount", 20),
    ).albums
    songs = track_page(
        call.db,
        call.me,
        scope,
        sort=None,
        descending=False,
        offset=number_param(call, "songOffset", 0, EVERYTHING),
        limit=number_param(call, "songCount", 20),
    ).tracks
    return {
        "searchResult3": {
            "artist": [
                {"id": artist_id(folder, a.key), "name": a.name, "albumCount": a.albums}
                for a in artists
            ],
            "album": [_album(folder, a) for a in albums],
            "song": song_entries(call, folder, songs),
        }
    }


@method("getRandomSongs")
def get_random_songs(call: Call) -> dict[str, Any]:
    folder = music_folder(call)
    scope = list_scope(
        folder,
        genre=call.params.get("genre") or None,
        from_year=_year(call, "fromYear"),
        to_year=_year(call, "toYear"),
    )
    songs = random_tracks(call.db, call.me, scope, count=number_param(call, "size", 10))
    return {"randomSongs": {"song": song_entries(call, folder, songs)}}


@method("getGenres")
def get_genres(call: Call) -> dict[str, Any]:
    """The genres in My Library (or the folder asked for), with counts."""
    found = genres(call.db, call.me, list_scope(music_folder(call)))
    return {
        "genres": {
            "genre": [
                {"value": g.name, "songCount": g.songs, "albumCount": g.albums}
                for g in found
            ]
        }
    }


@method("getSongsByGenre")
def get_songs_by_genre(call: Call) -> dict[str, Any]:
    folder = music_folder(call)
    page = track_page(
        call.db,
        call.me,
        list_scope(folder, genre=call.require("genre")),
        sort=None,
        descending=False,
        offset=number_param(call, "offset", 0, EVERYTHING),
        limit=number_param(call, "count", 10),
    )
    return {"songsByGenre": {"song": song_entries(call, folder, page.tracks)}}


# Things the app doesn't have, answered as empty so phone apps carry on.


@method("getArtistInfo2")
def get_artist_info2(call: Call) -> dict[str, Any]:
    """No biographies, pictures or similar artists: the app keeps none."""
    return {"artistInfo2": {}}


@method("getInternetRadioStations")
def get_internet_radio_stations(call: Call) -> dict[str, Any]:
    return {"internetRadioStations": {}}
