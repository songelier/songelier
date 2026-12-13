"""The right names of well-known artists, from a list built into the app. Nothing
is looked up outside.

A name is corrected when it differs from the right one only in capitals,
punctuation, accents, "&" for "and" or a leading "The", or when it is a known
misspelling. What isn't clear is left alone; `scripts/make_artist_names.py`, which
makes the list, has the rules.
"""

import gzip
import re
from collections import Counter
from collections.abc import Iterable
from functools import cache
from pathlib import Path

from songelier.music.tag_warnings import spelling_key

# One artist to a line: the name, and after tabs its misspellings as spelling
# keys. The lines that start with # say where it is from.
ARTIST_NAMES = Path(__file__).parent / "artist_names.txt.gz"

_THE_AT_THE_END = re.compile(r"^(.+), the$", re.IGNORECASE)


def name_key(name: str) -> str:
    """The spelling key of an artist, also when written "Beatles, The"."""
    return spelling_key(_THE_AT_THE_END.sub(r"\1", name.strip()))


@cache
def _names() -> dict[str, str]:
    names = {}
    with gzip.open(ARTIST_NAMES, "rt", encoding="utf-8") as lines:
        for line in lines:
            if line.startswith("#"):
                continue
            name, *misspelled = line.rstrip("\n").split("\t")
            names[name_key(name)] = name
            for key in misspelled:
                names[key] = name
    return names


def right_name(name: str) -> str | None:
    """The right name of a well-known artist, or None for any other."""
    return _names().get(name_key(name))


class ArtistNames:
    """How artists' names are to be spelled: a well-known artist by the list,
    another the way the Collection does if it has the artist, and else the way
    most of the songs do that are moved in."""

    def __init__(self, collection: Iterable[str] = (), keep: Iterable[str] = ()):
        """`collection` has the artist of every song in the Collection, and
        `keep` the names that stay as they are, as the Admin said."""
        self._collection = _spellings(collection)
        self._folder: dict[str, Counter[str]] = {}
        self._keep = {_lower(name) for name in keep}

    def moved_in(self, names: Iterable[str]) -> None:
        """Take note of the artist of every song that is moved in."""
        self._folder = _spellings(names)

    def correct(self, name: str) -> str:
        """The right spelling of a name, also of one that is kept. When the
        Collection has it in several ways, each can be an artist of its own."""
        if right := right_name(name):
            return right
        key = name_key(name)
        if key in self._collection:
            return self.in_collection(name) or name
        if spellings := self._folder.get(key):
            return _most_used(spellings)
        return name

    def in_collection(self, name: str) -> str | None:
        """How the Collection spells an artist, if it only does so in other
        ways than this."""
        spellings = self._collection.get(name_key(name))
        if not spellings or name in spellings:
            return None
        return _most_used(spellings)

    def is_kept(self, name: str) -> bool:
        return _lower(name) in self._keep

    def key(self, name: str) -> str:
        """The same for all spellings of an artist, except for names that are
        kept: those are only themselves."""
        return _lower(name if self.is_kept(name) else self.correct(name))


def _spellings(names: Iterable[str]) -> dict[str, Counter[str]]:
    """How often each spelling is used, by the artist's spelling key."""
    spellings: dict[str, Counter[str]] = {}
    for name, songs in Counter(names).items():
        if key := name_key(name):
            spellings.setdefault(key, Counter())[name.strip()] += songs
    return spellings


def _most_used(spellings: Counter[str]) -> str:
    # When several are used as much, the longest, which more likely has the "The"
    # and the dots that belong there.
    return max(spellings, key=lambda name: (spellings[name], len(name), name))


def _lower(name: str) -> str:
    """As TrackMetadata.album_key compares names."""
    return name.strip().lower()
