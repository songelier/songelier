"""Discover, a prototype: finding Creative Commons music to bring into the Inbox.

The web app asks this server, and the server asks a source. A source sits behind
one small interface, as cover search does (ADR-0006), so the browser never talks
to it and another source needs no frontend work. So far there is only
`SampleSource`, whose Albums are made up and which fetches nothing.
"""

from dataclasses import dataclass
from typing import Literal, Protocol
from xml.sax.saxutils import escape

Licence = Literal["CC0", "CC BY", "CC BY-SA", "CC BY-NC", "CC BY-NC-SA", "CC BY-ND"]

# Licences that allow selling and changing the music, not only listening to it.
FULLY_FREE: frozenset[Licence] = frozenset({"CC0", "CC BY", "CC BY-SA"})


@dataclass(frozen=True)
class FoundAlbum:
    """An Album a source offers."""

    id: str
    title: str
    artist: str
    year: int
    genre: str
    licence: Licence
    source: str  # where it comes from, such as "Jamendo"
    songs: int
    seconds: int


@dataclass(frozen=True)
class Picture:
    data: bytes
    mime: str


class Source(Protocol):
    """Where Discover finds music."""

    def genres(self) -> list[str]:
        """The genres to choose from, in the order to show them."""
        ...

    def search(
        self, text: str, genre: str | None, fully_free: bool
    ) -> list[FoundAlbum]:
        """Albums whose title or artist has `text` in it, of the genre if one is
        given, and only under FULLY_FREE licences if asked."""
        ...

    def cover(self, album_id: str) -> Picture | None:
        """An Album's cover, or None if there is no such Album."""
        ...


@dataclass(frozen=True)
class _Sample:
    album: FoundAlbum
    colours: tuple[str, str]  # for the made-up cover


_SAMPLES = [
    _Sample(
        FoundAlbum(
            id="s1",
            title="Low Tide Letters",
            artist="The Harbour Lamps",
            year=2024,
            genre="Folk",
            licence="CC BY",
            source="Jamendo",
            songs=10,
            seconds=41 * 60,
        ),
        colours=("#2f6f8f", "#e8c39e"),
    ),
    _Sample(
        FoundAlbum(
            id="s2",
            title="Glasshouse",
            artist="Mira Okonkwo",
            year=2023,
            genre="Electronic",
            licence="CC BY-NC",
            source="Free Music Archive",
            songs=8,
            seconds=37 * 60,
        ),
        colours=("#3b2a6b", "#7fe0c8"),
    ),
    _Sample(
        FoundAlbum(
            id="s3",
            title="Slow Light",
            artist="Pellucid",
            year=2022,
            genre="Ambient",
            licence="CC0",
            source="Internet Archive",
            songs=6,
            seconds=52 * 60,
        ),
        colours=("#1d3b3a", "#c9e4de"),
    ),
    _Sample(
        FoundAlbum(
            id="s4",
            title="Partitas in Plain Air",
            artist="Ensemble Lindegaard",
            year=2021,
            genre="Classical",
            licence="CC BY-SA",
            source="Musopen",
            songs=14,
            seconds=63 * 60,
        ),
        colours=("#5a3d2b", "#f1e3c6"),
    ),
    _Sample(
        FoundAlbum(
            id="s5",
            title="Corner Store Cosmos",
            artist="Lo Fidelity Club",
            year=2025,
            genre="Hip-hop",
            licence="CC BY-NC-SA",
            source="Free Music Archive",
            songs=12,
            seconds=34 * 60,
        ),
        colours=("#b04a2f", "#f6d36b"),
    ),
    _Sample(
        FoundAlbum(
            id="s6",
            title="Blue Hour Sessions",
            artist="Tove Brandt Trio",
            year=2024,
            genre="Jazz",
            licence="CC BY",
            source="Jamendo",
            songs=7,
            seconds=45 * 60,
        ),
        colours=("#183a6b", "#8fb3e8"),
    ),
    _Sample(
        FoundAlbum(
            id="s7",
            title="Paper Planets",
            artist="Kite Season",
            year=2023,
            genre="Rock",
            licence="CC BY-ND",
            source="Jamendo",
            songs=11,
            seconds=39 * 60,
        ),
        colours=("#6b1d3a", "#f2a7b8"),
    ),
    _Sample(
        FoundAlbum(
            id="s8",
            title="Maps for Small Rooms",
            artist="Ida Fjell",
            year=2025,
            genre="Soundtrack",
            licence="CC BY",
            source="ccMixter",
            songs=9,
            seconds=28 * 60,
        ),
        colours=("#2b4a2f", "#d8e8a0"),
    ),
]


class SampleSource:
    """Made-up Albums with drawn covers, to try Discover out with."""

    def genres(self) -> list[str]:
        return sorted({s.album.genre for s in _SAMPLES})

    def search(
        self, text: str, genre: str | None, fully_free: bool
    ) -> list[FoundAlbum]:
        words = text.strip().casefold()
        return [
            s.album
            for s in _SAMPLES
            if (genre is None or s.album.genre == genre)
            and (not fully_free or s.album.licence in FULLY_FREE)
            and words in f"{s.album.title} {s.album.artist}".casefold()
        ]

    def cover(self, album_id: str) -> Picture | None:
        sample = next((s for s in _SAMPLES if s.album.id == album_id), None)
        if sample is None:
            return None
        start, end = sample.colours
        initial = escape(sample.album.title[:1])
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300">
<defs><linearGradient id="g" x2="1" y2="1">
<stop offset="0" stop-color="{start}"/><stop offset="1" stop-color="{end}"/>
</linearGradient></defs>
<rect width="300" height="300" fill="url(#g)"/>
<text x="150" y="150" dy=".35em" text-anchor="middle" fill="#fff" fill-opacity=".85"
 font-family="sans-serif" font-weight="700" font-size="120">{initial}</text>
</svg>"""
        return Picture(svg.encode(), "image/svg+xml")
