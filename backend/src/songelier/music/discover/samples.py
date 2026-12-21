"""Made-up Albums with drawn covers, to try Discover out with in development,
where there is no real source. They can't be played or downloaded."""

from pathlib import Path
from xml.sax.saxutils import escape

from songelier.errors import NotFound
from songelier.music.discover import (
    AudioStream,
    FoundAlbum,
    FoundSong,
    Licence,
    Picture,
    Search,
    licence_at,
)

# Title, artist, year, genre, licence, songs, minutes and the cover's colours.
_ALBUMS = [
    ("Low Tide Letters", "The Harbour Lamps", 2024, "Folk", "by", 10, 41,
     ("#2f6f8f", "#e8c39e")),
    ("Glasshouse", "Mira Okonkwo", 2023, "Electronic", "by-nc", 8, 37,
     ("#3b2a6b", "#7fe0c8")),
    ("Slow Light", "Pellucid", 2022, "Ambient", "zero", 6, 52,
     ("#1d3b3a", "#c9e4de")),
    ("Partitas in Plain Air", "Ensemble Lindegaard", 2021, "Classical", "by-sa", 14,
     63, ("#5a3d2b", "#f1e3c6")),
    ("Corner Store Cosmos", "Lo Fidelity Club", 2025, "Hip-hop", "by-nc-sa", 12, 34,
     ("#b04a2f", "#f6d36b")),
    ("Blue Hour Sessions", "Tove Brandt Trio", 2024, "Jazz", "by", 7, 45,
     ("#183a6b", "#8fb3e8")),
    ("Paper Planets", "Kite Season", 2023, "Rock", "by-nd", 11, 39,
     ("#6b1d3a", "#f2a7b8")),
    ("Maps for Small Rooms", "Ida Fjell", 2025, "Soundtrack", "by", 9, 28,
     ("#2b4a2f", "#d8e8a0")),
]  # fmt: skip


def _licence(code: str) -> Licence:
    if code == "zero":
        url = "https://creativecommons.org/publicdomain/zero/1.0/"
    else:
        url = f"https://creativecommons.org/licenses/{code}/4.0/"
    licence = licence_at(url)
    assert licence is not None
    return licence


def _album(n: int) -> FoundAlbum:
    title, artist, year, genre, code, count, minutes, _ = _ALBUMS[n]
    seconds = minutes * 60 // count
    songs = tuple(
        FoundSong(
            id=f"{n + 1}-{i}",
            title=f"{title}, part {i}",
            number=i,
            seconds=seconds,
            licence=_licence(code),
            playable=False,
            downloadable=False,
        )
        for i in range(1, count + 1)
    )
    page = "https://github.com/songelier/songelier"
    return FoundAlbum("samples", str(n + 1), title, artist, year, genre, songs, page)


class SampleSource:
    key = "samples"
    name = "Made-up samples"

    def genres(self) -> list[str]:
        return sorted({album[3] for album in _ALBUMS})

    def search(self, search: Search) -> list[FoundAlbum]:
        words = search.text.strip().casefold()
        albums = [_album(n) for n in range(len(_ALBUMS))]
        return [
            album
            for album in albums
            if (search.genre is None or album.genre == search.genre)
            and (not search.fully_free or all(x.fully_free for x in album.licences))
            and words in f"{album.title} {album.artist}".casefold()
        ]

    def _index(self, album_id: str) -> int | None:
        n = int(album_id) - 1 if album_id.isdigit() else -1
        return n if 0 <= n < len(_ALBUMS) else None

    def album(self, album_id: str) -> FoundAlbum | None:
        n = self._index(album_id)
        return None if n is None else _album(n)

    def cover(self, album_id: str) -> Picture | None:
        n = self._index(album_id)
        if n is None:
            return None
        title = _ALBUMS[n][0]
        start, end = _ALBUMS[n][7]
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300">
<defs><linearGradient id="g" x2="1" y2="1">
<stop offset="0" stop-color="{start}"/><stop offset="1" stop-color="{end}"/>
</linearGradient></defs>
<rect width="300" height="300" fill="url(#g)"/>
<text x="150" y="150" dy=".35em" text-anchor="middle" fill="#fff" fill-opacity=".85"
 font-family="sans-serif" font-weight="700" font-size="120">{escape(title[:1])}</text>
</svg>"""
        return Picture(svg.encode(), "image/svg+xml")

    def stream(self, song_id: str, byte_range: str | None) -> AudioStream:
        raise NotFound("Made-up songs have no sound.")

    def download(self, song_id: str, folder: Path) -> Path:
        raise NotFound("Made-up songs can't be downloaded.")
