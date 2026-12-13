"""Browsing over OpenSubsonic (ADR-0007): music folders, artists, Albums,
songs, lists and search, from the same lists as the web app."""

import time
from typing import Any

from songelier.music.track_lists import (
    AlbumOrder,
    AlbumRow,
    TrackRow,
    album_page,
    artist_page,
    genres,
    random_tracks,
    track_page,
    tracks_by_id,
)
from songelier.subsonic.entries import (
    COLLECTION,
    EVERYTHING,
    FOLDERS,
    MY_LIBRARY,
    album_entry,
    album_folder,
    artist_id,
    keyed_id,
    list_scope,
    music_folder,
    number_param,
    song_entries,
    track_number,
    year_param,
)
from songelier.subsonic.protocol import GENERIC, NOT_FOUND, Call, SubsonicError, method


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
    keyed = keyed_id(call.require("id"), kind)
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
            "album": [album_entry(folder, a) for a in albums],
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
        "album": {
            **album_entry(folder, album),
            "song": song_entries(call, folder, songs),
        }
    }


@method("getMusicDirectory")
def get_music_directory(call: Call) -> dict[str, Any]:
    """The folder-style view: an artist's folder holds their Albums, an
    Album's folder its songs."""
    value = call.require("id")
    if artist := keyed_id(value, "ar"):
        folder, key = artist
        scope = list_scope(folder, artist=key)
        albums = album_page(call.db, call.me, scope, offset=0, limit=EVERYTHING).albums
        if albums:
            return {
                "directory": {
                    "id": value,
                    "name": albums[0].artist,
                    "child": [album_folder(folder, a) for a in albums],
                }
            }
    elif (album := keyed_id(value, "al")) and (found := _album_and_songs(call, *album)):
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
    return {"albumList2": {"album": [album_entry(folder, a) for a in albums]}}


@method("getAlbumList")
def get_album_list(call: Call) -> dict[str, Any]:
    folder, albums = _album_list(call)
    return {"albumList": {"album": [album_folder(folder, a) for a in albums]}}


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
            "album": [album_entry(folder, a) for a in albums],
            "song": song_entries(call, folder, songs),
        }
    }


@method("getRandomSongs")
def get_random_songs(call: Call) -> dict[str, Any]:
    folder = music_folder(call)
    scope = list_scope(
        folder,
        genre=call.params.get("genre") or None,
        from_year=year_param(call, "fromYear"),
        to_year=year_param(call, "toYear"),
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
