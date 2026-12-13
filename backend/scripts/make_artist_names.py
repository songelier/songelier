"""Make the list of well-known artists' names that a Migration corrects names by,
from MusicBrainz.

    uv run scripts/make_artist_names.py [--tables <folder>]

The source is MusicBrainz's core data (https://musicbrainz.org/doc/MusicBrainz_Database),
which is in the public domain (CC0). It is one file of about 8 GB. That is read as
it comes in, and only the tables needed are kept: in a temporary folder, or in
the one given, where they are used again the next time.

An artist is well known with enough releases. Doubt leaves an artist or a
misspelling out, as a wrong correction is worse than none:

- Two artists whose names differ only in what is corrected, such as Air and AIR,
  are both left out, unless one has nearly all of the releases.
- A misspelling is another name the artist has in MusicBrainz that is only a
  letter or two off. It is left out when it is also the name of another artist
  who has released anything, or could be that of two.
- A name the artist has also used, or was born with, isn't a misspelled one.
  Neither is one with something added, such as "Jr.": that can be someone else.
- Names with signs that no keyboard has are left out, or get the nearest one:
  "Pan-American", not "Pan•American".
- Artists who write their name in other letters than Latin ones are left out:
  people often have them in their own.
"""

import argparse
import gzip
import tarfile
import tempfile
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

from songelier.music.artist_names import ARTIST_NAMES, name_key

EXPORTS = "https://data.metabrainz.org/pub/musicbrainz/data/fullexport"
TABLES = ("artist", "artist_alias", "artist_credit_name", "release")
WELL_KNOWN = 15  # releases
ONE_WORD = 30  # for a name of one word, which others easily have too
NEARLY_ALL = 0.95
# The misspelled key must be this long, so that a letter off says something.
SHORTEST, LONG = 6, 10
# Not artists: "Various Artists", "[unknown]" and the like.
VARIOUS_ARTISTS = "1"
# The kinds of alias that can be misspellings: none given, and search hints. The
# others are names the artist has had: "Ricky Nelson" isn't a misspelled "Rick".
MISSPELLINGS = {r"\N", "3"}

# MusicBrainz writes names as a printer would; tags have what a keyboard has.
KEYBOARD = str.maketrans(
    {"‘": "'", "’": "'", "“": '"', "”": '"', "…": "..."}
    | {"‐": "-", "‑": "-", "–": "-", "•": "-", "×": "x", "★": "*", "☆": "*"}
)


def fetch(folder: Path) -> None:
    with urllib.request.urlopen(f"{EXPORTS}/LATEST") as answer:
        latest = answer.read().decode().strip()
    wanted = {"TIMESTAMP", *(f"mbdump/{table}" for table in TABLES)}
    url = f"{EXPORTS}/{latest}/mbdump.tar.bz2"
    with (
        urllib.request.urlopen(url) as answer,
        tarfile.open(fileobj=answer, mode="r|bz2") as tar,
    ):
        for member in tar:
            if member.name in wanted and (table := tar.extractfile(member)):
                print(f"Reading {member.name} …", flush=True)
                with (folder / Path(member.name).name).open("wb") as out:
                    while part := table.read(1 << 20):
                        out.write(part)
                wanted.remove(member.name)
                if not wanted:
                    return
    raise SystemExit(f"The export has no {', '.join(sorted(wanted))}.")


def rows(folder: Path, table: str) -> Iterator[list[str]]:
    """The rows of a table, as PostgreSQL's COPY writes them."""
    with (folder / table).open(encoding="utf-8", newline="\n") as lines:
        for line in lines:
            yield line.rstrip("\n").split("\t")


def can_be_typed(name: str) -> bool:
    return all(
        unicodedata.name(c, "").startswith("LATIN") if c.isalpha() else c.isascii()
        for c in name
    )


def distance(a: str, b: str) -> int:
    """How many letters are wrong, missing, too many or swapped."""
    before: list[int] = []
    last = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        now = [i]
        for j, y in enumerate(b, start=1):
            cost = min(last[j] + 1, now[j - 1] + 1, last[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, before[j - 2] + 1)
            now.append(cost)
        before, last = last, now
    return last[-1]


def is_misspelling(key: str, right: str) -> bool:
    if len(key) < SHORTEST or key[0] != right[0]:
        return False
    if key.startswith(right) or right.startswith(key):
        return False
    # "Vol. 2" isn't a misspelled "Vol. 3".
    if [c for c in key if c.isdigit()] != [c for c in right if c.isdigit()]:
        return False
    most = 2 if len(right) >= LONG else 1
    return abs(len(key) - len(right)) <= most and 0 < distance(key, right) <= most


def count_releases(folder: Path) -> Counter[str]:
    """How many releases each artist has."""
    credited = Counter(row[3] for row in rows(folder, "release"))
    releases: Counter[str] = Counter()
    for credit, _, artist, *_ in rows(folder, "artist_credit_name"):
        releases[artist] += credited.get(credit, 0)
    return releases


def make_list(folder: Path) -> dict[str, list[str]]:
    """The names, each with the keys of its misspellings."""
    releases = count_releases(folder)
    by_key: dict[str, Counter[str]] = defaultdict(Counter)  # releases by name
    ids: dict[str, set[str]] = defaultdict(set)
    for artist, _, name, *_ in rows(folder, "artist"):
        if artist == VARIOUS_ARTISTS or name.startswith("["):
            continue
        if releases[artist] and (key := name_key(name)):
            by_key[key][name.translate(KEYBOARD)] += releases[artist]
            if releases[artist] >= WELL_KNOWN:
                ids[key].add(artist)

    right: dict[str, str] = {}
    of_artist: dict[str, str] = {}  # the key of each well-known artist
    for key, artists in ids.items():
        ((name, most),) = by_key[key].most_common(1)
        if (
            most >= NEARLY_ALL * by_key[key].total()
            and (most >= ONE_WORD or len(name.split()) > 1)
            and can_be_typed(name)
        ):
            right[key] = name
            of_artist |= dict.fromkeys(artists, key)

    could_be: dict[str, set[str]] = defaultdict(set)
    for _, artist, alias, _, _, _, kind, *_ in rows(folder, "artist_alias"):
        if kind in MISSPELLINGS and (key := of_artist.get(artist)):
            misspelled = name_key(alias)
            if misspelled not in by_key and is_misspelling(misspelled, key):
                could_be[misspelled].add(key)
    names: dict[str, list[str]] = {name: [] for name in right.values()}
    for misspelled, keys in could_be.items():
        if len(keys) == 1:
            names[right[keys.pop()]].append(misspelled)
    return names


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--tables", type=Path, help="where to keep the tables")
    folder: Path | None = parser.parse_args().tables
    with tempfile.TemporaryDirectory() as temporary:
        folder = folder or Path(temporary)
        if not all((folder / name).exists() for name in ("TIMESTAMP", *TABLES)):
            folder.mkdir(parents=True, exist_ok=True)
            fetch(folder)
        names = make_list(folder)
        made = (folder / "TIMESTAMP").read_text().split()[0]
    lines = [
        f"# Artists' names from MusicBrainz's core data of {made}, which is in the",
        "# public domain (CC0): https://musicbrainz.org/doc/MusicBrainz_Database",
        "# Made by scripts/make_artist_names.py.",
        *("\t".join([name, *sorted(names[name])]) for name in sorted(names)),
    ]
    # Without the time, so that the same data makes the same file.
    text = "\n".join(lines) + "\n"
    ARTIST_NAMES.write_bytes(gzip.compress(text.encode(), 9, mtime=0))
    misspellings = sum(map(len, names.values()))
    print(
        f"{len(names)} artists, {misspellings} misspellings,"
        f" {ARTIST_NAMES.stat().st_size} bytes"
    )


if __name__ == "__main__":
    main()
