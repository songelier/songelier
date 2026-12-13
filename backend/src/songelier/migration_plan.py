"""What a Migration will do: which songs come along, which Albums go straight
into the Collection, which are held back and why, and what is put right on the
way. It is worked out from the scan alone and changes nothing, so the Admin
sees it before any music is sent.
"""

import dataclasses
import itertools
import re
from collections import Counter, defaultdict
from collections.abc import Container, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from songelier.itunes_library import find_files, location, metadata_from
from songelier.storage import IMAGES, READABLE_AUDIO, TrackMetadata

PODCAST = "Podcasts"
VIDEO = "Videos"
AUDIOBOOK = "Audiobooks"
STREAM = "Web streams"
PROTECTED = "Copy-protected songs"
FORMAT = "Formats Songelier doesn't play"
UNREADABLE = "Files that can't be read"
NO_FILE = "Songs in the library file that have no file here"
DOUBLE = "The same song twice in an Album: the best file is used"
ALREADY_THERE = "Albums that are in the Collection already"

VIDEOS = {".m4v", ".mov", ".avi", ".mkv", ".mpg", ".mpeg", ".wmv"}
AUDIOBOOKS = {".m4b", ".aa", ".aax"}
# Audiobooks ripped from CDs are only told apart by their genre.
AUDIOBOOK_GENRES = {"audiobook", "audiobooks", "lydbog", "lydbøger"}
PODCAST_GENRES = {"podcast", "podcasts"}
# Where iTunes and Music keep them, for files no library file knows.
PODCAST_FOLDER = "podcasts"
AUDIOBOOK_FOLDER = "audiobooks"
MEANINGLESS_GENRES = {"255"}
LOSSLESS = {"alac", "flac"}
# A dash garbled by an old Windows encoding, left at the end of a name.
_GARBLED_END = re.compile(r"[\s\x96]+$")


@dataclass(frozen=True)
class ScannedFile:
    """A file as the page saw it. Without metadata when it couldn't be read,
    or isn't a kind Songelier plays."""

    path: str  # in the chosen folder
    size: int
    metadata: TrackMetadata | None = None
    has_video: bool = False

    @property
    def suffix(self) -> str:
        return PurePosixPath(self.path).suffix.lower()

    @property
    def folder(self) -> str:
        return self.path.rpartition("/")[0]


@dataclass
class Song:
    file: ScannedFile
    metadata: TrackMetadata
    # Its entries in the library file; the first one's tags are used.
    entries: list[Mapping[str, Any]] = field(default_factory=list)

    @property
    def place(self) -> tuple[int, int | None]:
        return (self.metadata.disc_number or 1, self.metadata.track_number)

    @property
    def quality(self) -> tuple[bool, float]:
        """Lossless is better, then more bytes for each second."""
        m = self.metadata
        return m.codec in LOSSLESS, self.file.size / (m.seconds or 1)

    def describe(self) -> str:
        return self.metadata.title or PurePosixPath(self.file.path).name


@dataclass
class Album:
    key: str
    songs: list[Song]
    # Why it waits in the Inbox instead of going straight into the Collection.
    reasons: list[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        return self.songs[0].metadata.album

    @property
    def artist(self) -> str:
        return self.songs[0].metadata.grouping_artist

    @property
    def size(self) -> int:
        return sum(s.file.size for s in self.songs)


@dataclass
class Fixes:
    """What is put right in the tags, by kind."""

    tidied: Counter[tuple[str, str]] = field(default_factory=Counter)
    genres_cleared: int = 0
    # Albums where songs get the year the others have, and how many songs.
    years: Counter[str] = field(default_factory=Counter)
    # Albums that were split, and how many songs were brought into them.
    joined: Counter[str] = field(default_factory=Counter)


@dataclass
class Plan:
    albums: list[Album] = field(default_factory=list)  # by artist and title
    left_out: list[Album] = field(default_factory=list)  # unticked by the Admin
    left_behind: dict[str, list[str]] = field(default_factory=dict)  # by reason
    fixes: Fixes = field(default_factory=Fixes)

    @property
    def songs(self) -> list[Song]:
        return [s for a in self.albums for s in a.songs]


def _reason_to_leave(
    file: ScannedFile | None, song: Mapping[str, Any] | None
) -> str | None:
    """Why a file, or a song in the library file, can't come along."""
    entry = song or {}
    suffix = file.suffix if file else PurePosixPath(location(entry)).suffix.lower()
    genre = str(entry.get("Genre", "")).strip().lower()
    if not genre and file and file.metadata:
        genre = file.metadata.genre.lower()
    folders: set[str] = set()
    if file and not song:
        folders = set(file.folder.lower().split("/"))
    # An .m4a is sound, though one with chapters can have pictures inside that
    # look like a video.
    video = file is not None and file.has_video and suffix != ".m4a"
    if not file and entry.get("Track Type") == "URL":
        return STREAM
    if entry.get("Podcast") or genre in PODCAST_GENRES or PODCAST_FOLDER in folders:
        return PODCAST
    if (
        video
        or suffix in VIDEOS
        or any(entry.get(k) for k in ("Has Video", "Music Video", "TV Show", "Movie"))
    ):
        return VIDEO
    if suffix in AUDIOBOOKS or genre in AUDIOBOOK_GENRES or AUDIOBOOK_FOLDER in folders:
        return AUDIOBOOK
    if entry.get("Protected") or suffix == ".m4p":
        return PROTECTED
    if not file:
        return NO_FILE
    if suffix not in READABLE_AUDIO:
        return FORMAT
    return None if file.metadata else UNREADABLE


def _described(song: Mapping[str, Any]) -> str:
    """A song in the library file that has no file to name it by."""
    names = (str(song.get(k, "")).strip() for k in ("Artist", "Album", "Name"))
    return ": ".join(n for n in names if n) or "A song without a name"


def _tidy(value: str) -> str:
    return " ".join(_GARBLED_END.sub("", value).split())


def _fix_tags(song: Song, fixes: Fixes) -> None:
    changes: dict[str, str] = {}
    for name in ("title", "artist", "album", "album_artist", "genre"):
        value = getattr(song.metadata, name)
        if (tidy := _tidy(value)) != value:
            changes[name] = tidy
            fixes.tidied[(value, tidy)] += 1
    if song.metadata.genre in MEANINGLESS_GENRES:
        changes["genre"] = ""
        fixes.genres_cleared += 1
    if changes:
        song.metadata = dataclasses.replace(song.metadata, **changes)


def _join_split(albums: dict[str, list[Song]], fixes: Fixes) -> None:
    """Bring Albums together that are only split because some songs don't say
    whose Album it is: a song that isn't marked as part of a compilation like
    the rest, a compilation nobody marked, or a guest on someone's Album.

    Only when it is clear: no album artist is given, the numbers fit together,
    and all say the Album has as many tracks. What isn't clear is held back.
    """
    by_title: dict[str, list[str]] = defaultdict(list)
    for key, songs in albums.items():
        by_title[songs[0].metadata.album.lower()].append(key)
    for title, keys in by_title.items():
        unsaid = [
            k for k in keys if not any(s.metadata.album_artist for s in albums[k])
        ]
        if not title or len(unsaid) < 2:
            continue
        marked = [k for k in unsaid if albums[k][0].metadata.compilation]
        loose = [k for k in unsaid if k not in marked]
        if marked:
            (main,) = marked
            for key in loose:
                if _fits(albums[key], albums[main]):
                    _bring_into(albums, main, [key], fixes, compilation=True)
        elif all(
            _fits(albums[a], albums[b]) for a, b in itertools.permutations(loose, 2)
        ):
            main = max(loose, key=lambda k: len(albums[k]))
            artist = albums[main][0].metadata.artist
            rest = [k for k in loose if k != main]
            if 2 * len(albums[main]) > sum(len(albums[k]) for k in loose):
                _bring_into(albums, main, rest, fixes, album_artist=artist)
            elif len(loose) > 2:
                _bring_into(albums, main, rest, fixes, compilation=True)


def _fits(part: list[Song], whole: list[Song]) -> bool:
    """Whether songs can belong to an Album: all have a number it doesn't use
    yet, and say what it says about how many tracks their disc has. What else is
    wrong with the Album doesn't matter."""
    used = {s.place for s in whole}
    counts = {(s.place[0], s.metadata.track_count) for s in whole}
    return all(
        s.metadata.track_number
        and s.metadata.track_count
        and s.place not in used
        and (s.place[0], s.metadata.track_count) in counts
        for s in part
    )


def _bring_into(
    albums: dict[str, list[Song]],
    main: str,
    others: list[str],
    fixes: Fixes,
    **changes: Any,
) -> None:
    """Make one Album of these, whose songs all get the changed tags."""
    songs = albums.pop(main)
    joined = [s for key in others for s in albums.pop(key)]
    for song in songs + joined:
        song.metadata = dataclasses.replace(song.metadata, **changes)
    metadata = songs[0].metadata
    albums.setdefault(metadata.album_key, []).extend(songs + joined)
    fixes.joined[f"{metadata.grouping_artist}: {metadata.album}"] += len(joined)


def _fill_years(album: Album, fixes: Fixes) -> None:
    """Give songs without a year their Album's, when the others agree on one."""
    years = {s.metadata.year for s in album.songs if s.metadata.year}
    if len(years) != 1 or not album.title:
        return
    for song in album.songs:
        if not song.metadata.year:
            song.metadata = dataclasses.replace(song.metadata, year=min(years))
            fixes.years[f"{album.artist}: {album.title}"] += 1


def _keep_best(album: Album) -> list[Song]:
    """Keep the best file of each song the Album has more than once: the same
    number and the same title. Returns the others."""
    if not album.title:
        return []
    best: dict[tuple[Any, ...], Song] = {}
    for song in album.songs:
        same = (*song.place, song.metadata.title.casefold() or song.file.path)
        if same not in best or song.quality > best[same].quality:
            best[same] = song
    kept = {id(s) for s in best.values()}
    others = [s for s in album.songs if id(s) not in kept]
    album.songs = [s for s in album.songs if id(s) in kept]
    return others


def _some(names: Iterable[str]) -> str:
    """The first few names, and how many more there are."""
    names = list(names)
    more = len(names) - 3
    return ", ".join(names[:3]) + (f" and {more} more" if more > 0 else "")


def _reasons(album: Album, same_title: list[Album]) -> list[str]:
    """What would put songs of this Album in the wrong place. A missing year or
    cover doesn't."""
    reasons = []
    for label, name in (
        ("title", "title"),
        ("artist", "artist"),
        ("album", "album"),
        ("track number", "track_number"),
    ):
        missing = [s.describe() for s in album.songs if not getattr(s.metadata, name)]
        if missing:
            reasons.append(f"No {label}: {_some(missing)}")

    titles: dict[tuple[int, int | None], set[str]] = defaultdict(set)
    for song in album.songs:
        if song.metadata.track_number:
            titles[song.place].add(song.metadata.title)
    several_discs = len({disc for disc, _ in titles}) > 1
    for (disc, number), names in sorted(titles.items(), key=lambda item: str(item[0])):
        if len(names) > 1 and album.title:
            where = (
                f"Disc {disc}, track {number}" if several_discs else f"Track {number}"
            )
            reasons.append(f"{where} is several songs: {_some(sorted(names))}")

    # Two artists can both have a "Greatest Hits". When both have a track 1
    # they are two Albums; when their numbers fit together, they are one.
    others = {
        other.artist
        for other in same_title
        if other is not album and not titles.keys() & {s.place for s in other.songs}
    }
    if album.title and others:
        reasons.append(
            f"Other songs of this Album have another album artist: "
            f"{_some(sorted(others))}"
        )
    return reasons


def _in_folder(path: str, folders: set[str]) -> bool:
    return any(str(parent) in folders for parent in PurePosixPath(path).parents)


def make_plan(
    files: list[ScannedFile],
    library: Mapping[str, Any] | None = None,
    skip_folders: Iterable[str] = (),
    skip_albums: Iterable[str] = (),
    collection: Container[str] = (),
) -> Plan:
    """Work out the plan. `library` is what `read_library` gives; folders and
    Albums (by their key) to skip are the ones the Admin unticked, and
    `collection` has the keys of the Albums that are there already."""
    plan = Plan()
    left: dict[str, list[str]] = defaultdict(list)
    folders_with_cover = {f.folder for f in files if f.suffix in IMAGES}
    music = [f for f in files if f.suffix not in IMAGES]
    songs_there = library["songs"] if library else []
    entries = find_files(
        songs_there,
        {f.path: f.metadata.title if f.metadata else "" for f in music},
    )

    folders = set(skip_folders)
    albums: dict[str, list[Song]] = defaultdict(list)
    for file in music:
        if _in_folder(file.path, folders):
            continue
        known = entries.get(file.path, [])
        entry = known[0] if known else None
        if reason := _reason_to_leave(file, entry):
            left[reason].append(file.path)
            continue
        assert file.metadata is not None
        metadata = file.metadata
        if entry:
            metadata = metadata_from(entry, metadata)
        if file.folder in folders_with_cover:
            metadata = dataclasses.replace(metadata, has_artwork=True)
        song = Song(file, metadata, known)
        _fix_tags(song, plan.fixes)
        albums[song.metadata.album_key].append(song)

    matched = {id(entry) for known in entries.values() for entry in known}
    for entry in songs_there:
        if id(entry) not in matched and (reason := _reason_to_leave(None, entry)):
            left[reason].append(_described(entry))

    _join_split(albums, plan.fixes)
    by_title: dict[str, list[Album]] = defaultdict(list)
    skipped = set(skip_albums)
    for key, songs in albums.items():
        songs.sort(key=lambda s: (s.place[0], s.place[1] or 0, s.describe().lower()))
        album = Album(key, songs)
        if key in skipped:
            plan.left_out.append(album)
            continue
        if album.title and key in collection:
            left[ALREADY_THERE].extend(s.file.path for s in songs)
            continue
        left[DOUBLE].extend(s.file.path for s in _keep_best(album))
        _fill_years(album, plan.fixes)
        plan.albums.append(album)
        by_title[album.title.strip().lower()].append(album)
    for album in plan.albums:
        album.reasons = _reasons(album, by_title[album.title.strip().lower()])

    for some in (plan.albums, plan.left_out):
        some.sort(key=lambda a: (a.artist.lower(), a.title.lower()))
    plan.left_behind = {
        reason: sorted(left[reason], key=str.lower)
        for reason in (
            *(PROTECTED, FORMAT, UNREADABLE, NO_FILE, DOUBLE, ALREADY_THERE),
            *(PODCAST, VIDEO, AUDIOBOOK, STREAM),
        )
        if left[reason]
    }
    return plan
