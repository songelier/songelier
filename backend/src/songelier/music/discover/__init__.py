"""Discover: finding music to download into the Inbox (ADR-0013).

The web app asks this server, and the server asks its sources, such as Jamendo
(`jamendo.py`). Each source sits behind the same small interface, `Source`, so
another one needs no frontend work. A search goes to every source at once, and
one that can't be reached is named while the others' Albums still show.

A source is only ever asked when a Member searches, plays or downloads, and the
browser sees it only through this server.

Sources can also come from other installed packages (ADR-0014): each names a
`MakeSource` in the entry point group `SOURCES_GROUP`.
"""

import re
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from songelier.errors import DomainError, NotFound
from songelier.music.discover.web import Open

# Licences that allow selling and changing the music, not only listening to it.
FULLY_FREE = frozenset({"CC0", "CC BY", "CC BY-SA", "Free Art License"})


class SourceUnavailable(DomainError):
    """A source can't be reached, or is busy."""

    def __init__(self, source_name: str) -> None:
        super().__init__(f"Can't reach {source_name} right now. Try again later.")


@dataclass(frozen=True)
class Licence:
    name: str  # such as "CC BY-NC-SA"
    url: str  # the licence's own page

    @property
    def fully_free(self) -> bool:
        return self.name in FULLY_FREE


_CREATIVE_COMMONS = re.compile(r"https?://creativecommons\.org/licenses/([a-z+-]+)/")
_CC0 = re.compile(r"https?://creativecommons\.org/publicdomain/zero/")
_FREE_ART = re.compile(r"https?://(www\.)?artlibre\.org/")


def licence_at(url: str) -> Licence | None:
    """The licence a URL names, or None for one this app doesn't know."""
    if match := _CREATIVE_COMMONS.match(url):
        return Licence(f"CC {match[1].upper()}", url)
    if _CC0.match(url):
        return Licence("CC0", url)
    if _FREE_ART.match(url):
        return Licence("Free Art License", url)
    return None


@dataclass(frozen=True)
class FoundSong:
    id: str  # the source's own
    title: str
    number: int  # its place on its disc
    seconds: int
    licence: Licence | None  # None from a source without licences
    playable: bool  # whether the source can play it to preview
    downloadable: bool  # whether its artist allows downloading it
    disc: int = 1  # which of the Album's discs it is on


@dataclass(frozen=True)
class FoundAlbum:
    source: str  # the source's key, such as "jamendo"
    id: str  # the source's own
    title: str
    artist: str
    year: int | None
    genre: str  # one of the source's genres, or ""
    songs: tuple[FoundSong, ...]
    page: str  # the Album's page at the source, which it asks to be linked to

    @property
    def licences(self) -> list[Licence]:
        """Each licence its songs come under, once."""
        licences = [song.licence for song in self.songs if song.licence]
        return list({licence.name: licence for licence in licences}.values())

    @property
    def fully_free(self) -> bool:
        """Whether all its songs come under FULLY_FREE licences."""
        return all(song.licence and song.licence.fully_free for song in self.songs)

    @property
    def seconds(self) -> int:
        return sum(song.seconds for song in self.songs)

    @property
    def discs(self) -> int:
        return max((song.disc for song in self.songs), default=1)

    @property
    def downloadable(self) -> bool:
        return any(song.downloadable for song in self.songs)


@dataclass(frozen=True)
class Search:
    text: str = ""  # in titles and artists; empty for what's popular
    genre: str | None = None  # one of the sources' genres
    fully_free: bool = False  # only music under FULLY_FREE licences


@dataclass(frozen=True)
class Picture:
    data: bytes
    mime: str


@dataclass
class AudioStream:
    """A song's audio as the source sends it, whole or the range asked for."""

    status: int  # 200, or 206 for a range
    media_type: str
    length: int | None
    content_range: str | None
    chunks: Iterator[bytes]


class Source(Protocol):
    """Where Discover finds music. Its methods raise SourceUnavailable when it
    can't be reached."""

    key: str  # in addresses, such as "jamendo"
    name: str  # shown to Members, such as "Jamendo"
    # Whether its songs come under licences, such as Creative Commons ones.
    licensed: bool

    def genres(self) -> list[str]:
        """The genres a search may ask for."""
        ...

    def search(self, search: Search) -> list[FoundAlbum]:
        """Albums found, best first."""
        ...

    def album(self, album_id: str) -> FoundAlbum | None:
        """One Album with all its songs, or None if there is no such Album."""
        ...

    def cover(self, album_id: str) -> Picture | None:
        """An Album's cover, a JPEG or PNG, or None if it has none."""
        ...

    def stream(self, song_id: str, byte_range: str | None) -> AudioStream:
        """A song's audio, to preview it. `byte_range` is a Range header, for
        playing from the middle. Raises NotFound for no such song."""
        ...

    def download(self, song_id: str, folder: Path) -> Path:
        """Save a song's audio file in the folder, and say where."""
        ...


# Where other packages name their sources (ADR-0014).
SOURCES_GROUP = "songelier.discover_sources"

# What such a package names: given how to reach the internet, its source, or
# None when it isn't set up. It reads its own settings, from the environment.
type MakeSource = Callable[[Open], Source | None]


@dataclass(frozen=True)
class Found:
    albums: list[FoundAlbum]
    unavailable: list[str]  # names of sources that couldn't be reached


class Discover:
    """The sources this server finds music in. Without any, Discover is off."""

    def __init__(self, sources: Sequence[Source]) -> None:
        self._sources = {source.key: source for source in sources}

    @property
    def on(self) -> bool:
        return bool(self._sources)

    def source(self, key: str) -> Source:
        if key not in self._sources:
            raise NotFound("That source isn't used here.")
        return self._sources[key]

    @property
    def sources(self) -> list[Source]:
        return list(self._sources.values())

    def genres(self) -> list[str]:
        return sorted({g for source in self._sources.values() for g in source.genres()})

    def search(self, search: Search) -> Found:
        """Ask every source at once; with a genre, only those that know it."""
        asked = [
            source
            for source in self._sources.values()
            if search.genre is None or search.genre in source.genres()
        ]
        albums: list[FoundAlbum] = []
        unavailable: list[str] = []
        if not asked:
            return Found(albums, unavailable)
        with ThreadPoolExecutor(len(asked)) as pool:
            answers = [(s, pool.submit(s.search, search)) for s in asked]
            for source, answer in answers:
                try:
                    albums += answer.result()
                except SourceUnavailable:
                    unavailable.append(source.name)
        if search.fully_free:  # also from sources that don't know licences
            albums = [album for album in albums if album.fully_free]
        return Found(albums, unavailable)
