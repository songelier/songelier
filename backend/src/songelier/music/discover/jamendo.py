"""Jamendo, a source of Creative Commons music (https://developer.jamendo.com).

Every request carries the instance's own client id: Jamendo's terms ask each
application to register one, and not to share it. Albums are found through their
songs, as only songs can be searched by text, genre and licence: one song per
Album, and then each Album's songs. Licences are a song's, not an Album's.

Songs are previewed and downloaded as Jamendo's VBR MP3s ("mp32"): it has them
for every song, with some tags. Its FLACs, where there are any, come without.
Every song can be heard, from the address Jamendo gives it on its own storage;
only those whose artist allows it can be downloaded.

An Album's cover is asked for with one of its songs: for some Albums, the Album
alone gets Jamendo's placeholder. Which song, Jamendo says with the Album.
"""

import html
import json
import logging
import re
import threading
import urllib.parse
from collections import OrderedDict
from collections.abc import Iterator
from pathlib import Path
from typing import Any, BinaryIO

from songelier.errors import NotFound
from songelier.music.discover import (
    AudioStream,
    FoundAlbum,
    FoundSong,
    Picture,
    Search,
    SourceUnavailable,
    licence_at,
)
from songelier.music.discover.web import Answer, Missing, Open, Unreachable
from songelier.storage.audio_files import MAX_IMAGE_BYTES, image_type

log = logging.getLogger(__name__)

API = "https://api.jamendo.com/v3.0"
COVERS = "https://usercontent.jamendo.com"
PAGES = "https://www.jamendo.com/album"
AUDIO_FORMAT = "mp32"
COVER_PIXELS = 600
# Songs asked for in a search, each from another Album.
SEARCH_LIMIT = 40
MAX_ANSWER_BYTES = 5_000_000
MAX_SONG_BYTES = 500_000_000
CHUNK_BYTES = 64 * 1024
# Songs whose address to hear them at is kept, and Albums whose song to ask
# for their cover with: a few searches' worth.
REMEMBERED = 2000

# Our genres and Jamendo's tags for them: those it makes charts of.
GENRES = {
    "Classical": "classical",
    "Electronic": "electronic",
    "Hip-hop": "hiphop",
    "Jazz": "jazz",
    "Lounge": "lounge",
    "Metal": "metal",
    "Pop": "pop",
    "Relaxation": "relaxation",
    "Rock": "rock",
    "Singer-songwriter": "songwriter",
    "Soundtrack": "soundtrack",
    "World": "world",
}
_GENRE_OF_TAG = {tag: genre for genre, tag in GENRES.items()}
_RANGE = re.compile(r"bytes=\d*-\d*")


def _number(value: object) -> int:
    try:
        return int(str(value))
    except ValueError:
        return 0


def _genre(track: dict[str, Any]) -> str:
    """The first of a song's genres that is one of ours."""
    tags = (track.get("musicinfo") or {}).get("tags") or {}
    return next(
        (_GENRE_OF_TAG[t] for t in tags.get("genres") or [] if t in _GENRE_OF_TAG), ""
    )


def _text(value: object) -> str:
    """A name as Jamendo gives it, some with "&amp;" for "&"."""
    return html.unescape(str(value or "")).strip()


def _on_storage(url: str) -> bool:
    """Whether an address is on Jamendo's storage, where it keeps the songs."""
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (
        host == "storage.jamendo.com" or host.endswith(".storage.jamendo.com")
    )


def _cover_song(result: dict[str, Any]) -> str:
    """The song Jamendo asks for an Album's cover with, in the address it gives
    for the cover; "" when it gives none."""
    query = urllib.parse.urlsplit(str(result.get("image") or "")).query
    song_id = urllib.parse.parse_qs(query).get("trackid", [""])[0]
    return song_id if song_id.isdigit() else ""


def _chunks(body: BinaryIO) -> Iterator[bytes]:
    with body:
        while chunk := body.read(CHUNK_BYTES):
            yield chunk


class JamendoSource:
    key = "jamendo"
    name = "Jamendo"

    def __init__(self, client_id: str, open_url: Open) -> None:
        self._client_id = client_id
        self._open = open_url
        # Where to hear each song, as Jamendo said with the Albums found.
        self._audio: OrderedDict[str, str] = OrderedDict()
        # The song of each Album to ask for its cover with.
        self._cover_songs: OrderedDict[str, str] = OrderedDict()
        self._lock = threading.Lock()

    def genres(self) -> list[str]:
        return list(GENRES)

    def search(self, search: Search) -> list[FoundAlbum]:
        params: dict[str, object] = {
            "limit": SEARCH_LIMIT,
            "groupby": "album_id",
            "include": "musicinfo",
        }
        if search.text.strip():
            params["search"] = search.text.strip()
        else:
            params["boost"] = "popularity_total"
        if search.genre is not None:
            if search.genre not in GENRES:
                return []
            params["tags"] = GENRES[search.genre]
        if search.fully_free:
            params["ccnc"] = params["ccnd"] = "false"
        genres: dict[str, str] = {}
        for track in self._get("tracks", params):
            album_id = str(track.get("album_id") or "")
            if album_id.isdigit() and album_id not in genres:
                # The genre searched for may not be the song's first.
                genres[album_id] = search.genre or _genre(track)
        albums = self._albums(genres)
        if search.fully_free:  # the filter was on one song of each
            albums = [a for a in albums if all(x.fully_free for x in a.licences)]
        return albums

    def album(self, album_id: str) -> FoundAlbum | None:
        if not album_id.isdigit():
            return None
        tracks = self._get("tracks", {"album_id": album_id, "include": "musicinfo"})
        albums = self._albums({album_id: _genre(tracks[0]) if tracks else ""})
        return albums[0] if albums else None

    def cover(self, album_id: str) -> Picture | None:
        if not album_id.isdigit():
            return None
        with self._lock:
            song_id = self._cover_songs.get(album_id)
        if song_id is None:
            albums = self._get("albums", {"id": album_id})
            song_id = _cover_song(albums[0]) if albums else ""
            self._remember(self._cover_songs, album_id, song_id)
        params: dict[str, object] = {
            "type": "album",
            "id": album_id,
            "width": COVER_PIXELS,
        }
        if song_id:
            params["trackid"] = song_id
        query = urllib.parse.urlencode(params)
        try:
            data = self._open(f"{COVERS}?{query}", {}).read_all(MAX_IMAGE_BYTES)
        except Missing:
            return None
        except Unreachable:
            raise SourceUnavailable(self.name) from None
        # Without a cover of its own, an Album has a GIF of Jamendo's.
        mime = image_type(data)
        return None if mime is None else Picture(data, mime)

    def stream(self, song_id: str, byte_range: str | None) -> AudioStream:
        headers = (
            {"Range": byte_range} if byte_range and _RANGE.fullmatch(byte_range) else {}
        )
        if not song_id.isdigit():
            raise NotFound("That song is gone.")
        with self._lock:
            remembered = self._audio.get(song_id)
        try:
            answer = self._open(remembered or self._audio_of(song_id), headers)
        except Missing, Unreachable:
            if remembered is None:
                raise self._failed(song_id) from None
            # The address may have changed since: ask Jamendo again, once.
            try:
                answer = self._open(self._audio_of(song_id), headers)
            except Missing, Unreachable:
                raise self._failed(song_id) from None
        length = answer.headers.get("content-length", "")
        return AudioStream(
            status=answer.status,
            media_type="audio/mpeg",  # Jamendo says text/html
            length=int(length) if length.isdigit() else None,
            content_range=answer.headers.get("content-range"),
            chunks=_chunks(answer.body),
        )

    def download(self, song_id: str, folder: Path) -> Path:
        answer = self._file(song_id, "download", {})
        path = folder / f"{song_id}.mp3"
        try:
            with answer.body, path.open("wb") as out:
                left = MAX_SONG_BYTES
                while chunk := answer.body.read(CHUNK_BYTES):
                    left -= len(chunk)
                    if left < 0:
                        raise SourceUnavailable(self.name)
                    out.write(chunk)
        except OSError as error:
            path.unlink(missing_ok=True)
            raise SourceUnavailable(self.name) from error
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return path

    def _audio_of(self, song_id: str) -> str:
        """Where to hear a song, asking Jamendo."""
        tracks = self._get("tracks", {"id": song_id, "audioformat": AUDIO_FORMAT})
        url = str(tracks[0].get("audio") or "") if tracks else ""
        if not _on_storage(url):
            raise NotFound("That song can't be played.")
        self._remember(self._audio, song_id, url)
        return url

    def _failed(self, song_id: str) -> Exception:
        """A song couldn't be heard. Its address is forgotten, so the next try
        asks Jamendo for it again."""
        with self._lock:
            self._audio.pop(song_id, None)
        return SourceUnavailable(self.name)

    def _remember(self, memory: OrderedDict[str, str], key: str, value: str) -> None:
        with self._lock:
            memory[key] = value
            memory.move_to_end(key)
            while len(memory) > REMEMBERED:
                memory.popitem(last=False)

    def _file(self, song_id: str, action: str, headers: dict[str, str]) -> Answer:
        if not song_id.isdigit():
            raise NotFound("That song is gone.")
        query = urllib.parse.urlencode(
            {
                "client_id": self._client_id,
                "id": song_id,
                "action": action,
                "audioformat": AUDIO_FORMAT,
            }
        )
        try:
            return self._open(f"{API}/tracks/file/?{query}", headers)
        except Missing:
            raise NotFound("That song is gone.") from None
        except Unreachable:
            raise SourceUnavailable(self.name) from None

    def _get(self, path: str, params: dict[str, object]) -> list[dict[str, Any]]:
        """What Jamendo's API answers; SourceUnavailable for an error."""
        query = urllib.parse.urlencode(
            {"client_id": self._client_id, "format": "json", **params}
        )
        try:
            answer = self._open(f"{API}/{path}/?{query}", {})
            data = json.loads(answer.read_all(MAX_ANSWER_BYTES))
        except Missing, Unreachable, ValueError:
            raise SourceUnavailable(self.name) from None
        head = data.get("headers") if isinstance(data, dict) else None
        if not isinstance(head, dict) or head.get("code") != 0:
            code = head.get("code") if isinstance(head, dict) else None
            # Code 5 is a wrong client id, and 11 one that Jamendo stopped.
            log.warning("Jamendo answered with error code %s", code)
            raise SourceUnavailable(self.name)
        results = data.get("results")
        return (
            [r for r in results if isinstance(r, dict)]
            if isinstance(results, list)
            else []
        )

    def _albums(self, genres: dict[str, str]) -> list[FoundAlbum]:
        """These Albums with their songs, in this order. The genres are known
        from songs found; they are given for each Album id."""
        if not genres:
            return []
        params = {
            "id": " ".join(genres),
            "limit": len(genres),
            "audioformat": AUDIO_FORMAT,
            "audiodlformat": AUDIO_FORMAT,
        }
        found: dict[str, FoundAlbum] = {}
        for result in self._get("albums/tracks", params):
            album_id = str(result.get("id", ""))
            if album_id in genres and (
                album := self._album_of(result, genres[album_id])
            ):
                found[album_id] = album
        return [found[i] for i in genres if i in found]

    def _album_of(self, result: dict[str, Any], genre: str) -> FoundAlbum | None:
        songs = []
        for track in result.get("tracks") or []:
            if not isinstance(track, dict):
                continue
            licence = licence_at(str(track.get("license_ccurl") or ""))
            if licence is None:
                continue  # only music under a licence we know
            song_id = str(track.get("id", ""))
            audio = str(track.get("audio") or "")
            if _on_storage(audio):
                self._remember(self._audio, song_id, audio)
            songs.append(
                FoundSong(
                    id=song_id,
                    title=_text(track.get("name")),
                    number=_number(track.get("position")),
                    seconds=_number(track.get("duration")),
                    licence=licence,
                    playable=_on_storage(audio),
                    downloadable=track.get("audiodownload_allowed") in (True, "true"),
                )
            )
        if not songs:
            return None
        self._remember(self._cover_songs, str(result["id"]), _cover_song(result))
        year = str(result.get("releasedate") or "")[:4]
        return FoundAlbum(
            source=self.key,
            id=str(result["id"]),
            title=_text(result.get("name")),
            artist=_text(result.get("artist_name")),
            year=int(year) if year.isdigit() else None,
            genre=genre,
            songs=tuple(sorted(songs, key=lambda song: song.number)),
            page=f"{PAGES}/{result['id']}",
        )
