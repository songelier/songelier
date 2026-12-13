"""Warnings about likely tag problems: shown in the Inbox (ADR-0005). What
holds an Album back in a Migration is stricter: see migration_plan.py.

Warnings never block anything: they point at what is probably worth fixing.
"""

import re
import unicodedata

from songelier.storage import TrackMetadata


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
    known_artists: dict[str, str],
) -> list[str]:
    """What looks wrong about an Album, from its songs' tags.

    `other_album_artists` are the other album artists under the same album
    title, `imported_by` who brought the Album into the Collection already,
    and `known_artists` the Collection's artists by their spelling key.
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
    if not any(t.has_artwork for t in tracks):
        warnings.append("No artwork")
    if not any(t.year for t in tracks):
        warnings.append("No year")
    names = {t.album_artist for t in tracks} | {t.artist for t in tracks}
    for name in sorted(n for n in names if n):
        known = known_artists.get(spelling_key(name))
        if known and known != name:
            warnings.append(f"{name} is spelled {known} in the Collection")
    return warnings
