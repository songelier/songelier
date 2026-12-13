"""Warnings about likely tag problems: shown in the Inbox (ADR-0005). What
holds an Album back in a Migration is stricter: see migration/plan.py.

Warnings never block anything: they point at what is probably worth fixing.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterable

from songelier.storage.audio_files import TrackMetadata


def track_warnings(metadata: TrackMetadata) -> list[str]:
    """What a song is missing that its Album needs."""
    return [
        f"No {label}"
        for label, value in (
            ("title", metadata.title),
            ("artist", metadata.artist),
            ("album", metadata.album),
            ("track number", metadata.track_number),
        )
        if not value
    ]


def some(names: Iterable[str]) -> str:
    """The first few names, and how many more there are."""
    names = list(names)
    more = len(names) - 3
    return ", ".join(names[:3]) + (f" and {more} more" if more > 0 else "")


def shared_numbers(tracks: Iterable[TrackMetadata]) -> list[str]:
    """Where an Album uses one track number for songs with different titles."""
    titles: dict[tuple[int, int], set[str]] = defaultdict(set)
    for track in tracks:
        if track.track_number:
            titles[track.disc_number or 1, track.track_number].add(track.title)
    several_discs = len({disc for disc, _ in titles}) > 1
    return [
        (f"Disc {disc}, track {number}" if several_discs else f"Track {number}")
        + f" is several songs: {some(sorted(names))}"
        for (disc, number), names in sorted(titles.items())
        if len(names) > 1
    ]


def spelling_key(name: str) -> str:
    """A name with what tells spellings apart taken out: case, spaces,
    punctuation, accents, "&" for "and" and a leading "The"."""
    name = unicodedata.normalize("NFKD", name.lower().replace("&", " and "))
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = re.sub(r"^the\b", "", name.strip())
    return re.sub(r"[\W_]+", "", name)


def album_warnings(
    tracks: list[TrackMetadata],
    *,
    other_album_artists: set[str],
    imported_by: list[str],
    in_collection: Callable[[str], str | None],
) -> list[str]:
    """What looks wrong about an Album, from its songs' tags.

    `other_album_artists` are the other album artists under the same album
    title, `imported_by` who brought the Album into the Collection already,
    and `in_collection` tells how the Collection spells an artist, if it does
    so in another way.
    """
    warnings = []
    first = tracks[0]
    if first.album and other_album_artists:
        names = ", ".join(sorted(other_album_artists))
        warnings.append(
            f"Other Tracks of this album have another album artist: {names}"
        )
    if imported_by:
        warnings.append(
            f"Already in the Collection, Imported by {', '.join(imported_by)}"
        )
    if first.album:
        warnings += shared_numbers(tracks)
    if not any(t.has_artwork for t in tracks):
        warnings.append("No artwork")
    if not any(t.year for t in tracks):
        warnings.append("No year")
    names = {t.album_artist for t in tracks} | {t.artist for t in tracks}
    for name in sorted(n for n in names if n):
        if known := in_collection(name):
            warnings.append(f"{name} is spelled {known} in the Collection")
    return warnings
