"""What a Migration will do: which songs come along, which Albums go straight
into the Collection, which are held back and why, and what is put right on the
way. It is worked out from the scan alone and changes nothing, so the Admin
sees it before any music is sent.
"""

import dataclasses
import itertools
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from songelier.migration.itunes_library import (
    described,
    find_files,
    location,
    metadata_from,
)
from songelier.migration.songs_there import SongsThere, SongThere
from songelier.music.artist_names import ArtistNames
from songelier.music.tag_warnings import shared_numbers, some
from songelier.storage.audio_files import (
    IMAGES,
    LOSSLESS,
    READABLE_AUDIO,
    TrackMetadata,
)

PODCAST = "Podcasts"
VIDEO = "Videos"
AUDIOBOOK = "Audiobooks"
STREAM = "Web streams"
PROTECTED = "Copy-protected songs"
FORMAT = "Formats Songelier doesn't play"
UNREADABLE = "Files that can't be read"
NO_FILE = "Songs in the library file that have no file here"
DOUBLE = "The same song twice in an Album: the best file is used"

VIDEOS = {".m4v", ".mov", ".avi", ".mkv", ".mpg", ".mpeg", ".wmv"}
AUDIOBOOKS = {".m4b", ".aa", ".aax"}
# Audiobooks ripped from CDs are only told apart by their genre.
AUDIOBOOK_GENRES = {"audiobook", "audiobooks", "lydbog", "lydbøger"}
PODCAST_GENRES = {"podcast", "podcasts"}
# Where iTunes and Music keep them, for files no library file knows.
PODCAST_FOLDER = "podcasts"
AUDIOBOOK_FOLDER = "audiobooks"
MEANINGLESS_GENRES = {"255"}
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
    # What was put right in its tags: names, and the kinds of fix.
    tidied: list[tuple[str, str]] = field(default_factory=list)
    # Its artists' names as they were and as they should be: those corrected,
    # and those that the Admin keeps as they are.
    renamed: set[tuple[str, str]] = field(default_factory=set)
    not_renamed: set[tuple[str, str]] = field(default_factory=set)
    genre_cleared: bool = False
    year_filled_in: bool = False
    brought_in: bool = False  # into an Album that was split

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
    songs: list[Song]  # those to send
    # Those that Songelier has already, with what they are here.
    there: list[tuple[Song, SongThere]] = field(default_factory=list)
    # Why it waits in the Inbox instead of going straight into the Collection.
    reasons: list[str] = field(default_factory=list)

    @property
    def all_songs(self) -> list[Song]:
        return self.songs + [song for song, _ in self.there]

    @property
    def title(self) -> str:
        return self.all_songs[0].metadata.album

    @property
    def artist(self) -> str:
        return self.all_songs[0].metadata.grouping_artist

    @property
    def size(self) -> int:
        return sum(s.file.size for s in self.songs)


@dataclass
class Fixes:
    """What is put right in the tags of the songs to send, by kind."""

    tidied: Counter[tuple[str, str]] = field(default_factory=Counter)
    # Artists' names corrected, and those the Admin keeps as they are.
    names: Counter[tuple[str, str]] = field(default_factory=Counter)
    names_kept: Counter[tuple[str, str]] = field(default_factory=Counter)
    genres_cleared: int = 0
    # Albums where songs get the year the others have, and how many songs.
    years: Counter[str] = field(default_factory=Counter)
    # Albums that were split, and how many songs were brought into them.
    joined: Counter[str] = field(default_factory=Counter)

    def count(self, album: Album) -> None:
        name = f"{album.artist}: {album.title}"
        for song in album.songs:
            self.tidied.update(song.tidied)
            # An Album that is there already can have kept its own spelling.
            now = (song.metadata.artist, song.metadata.album_artist)
            self.names.update(r for r in song.renamed if r[1] in now)
            self.names_kept.update(song.not_renamed)
            self.genres_cleared += song.genre_cleared
            if song.year_filled_in:
                self.years[name] += 1
            if song.brought_in:
                self.joined[name] += 1


@dataclass
class Plan:
    # By artist and title, both here and below.
    albums: list[Album] = field(default_factory=list)  # with songs to send
    complete: list[Album] = field(default_factory=list)  # all there already
    left_out: list[Album] = field(default_factory=list)  # unticked by the Admin
    left_behind: dict[str, list[str]] = field(default_factory=dict)  # by reason
    fixes: Fixes = field(default_factory=Fixes)

    @property
    def songs(self) -> list[Song]:
        """Those to send."""
        return [s for a in self.albums for s in a.songs]

    @property
    def there(self) -> list[tuple[Song, SongThere]]:
        return [s for a in self.albums + self.complete for s in a.there]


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


def _tidy(value: str) -> str:
    return " ".join(_GARBLED_END.sub("", value).split())


def _fix_tags(song: Song) -> None:
    changes: dict[str, str] = {}
    for name in ("title", "artist", "album", "album_artist", "genre"):
        value = getattr(song.metadata, name)
        if (tidy := _tidy(value)) != value:
            changes[name] = tidy
            song.tidied.append((value, tidy))
    if song.metadata.genre in MEANINGLESS_GENRES:
        changes["genre"] = ""
        song.genre_cleared = True
    if changes:
        song.metadata = dataclasses.replace(song.metadata, **changes)


def _correct_names(song: Song, names: ArtistNames) -> None:
    changes: dict[str, str] = {}
    for name in ("artist", "album_artist"):
        value = getattr(song.metadata, name)
        if (right := names.correct(value)) == value:
            continue
        if names.is_kept(value):
            song.not_renamed.add((value, right))
        else:
            changes[name] = right
            song.renamed.add((value, right))
    if changes:
        song.metadata = dataclasses.replace(song.metadata, **changes)


def _join_split(albums: dict[str, list[Song]]) -> None:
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
                    _bring_into(albums, main, [key], compilation=True)
        elif all(
            _fits(albums[a], albums[b]) for a, b in itertools.permutations(loose, 2)
        ):
            main = max(loose, key=lambda k: len(albums[k]))
            artist = albums[main][0].metadata.artist
            rest = [k for k in loose if k != main]
            if 2 * len(albums[main]) > sum(len(albums[k]) for k in loose):
                _bring_into(albums, main, rest, album_artist=artist)
            elif len(loose) > 2:
                _bring_into(albums, main, rest, compilation=True)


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
    **changes: Any,
) -> None:
    """Make one Album of these, whose songs all get the changed tags."""
    songs = albums.pop(main)
    joined = [s for key in others for s in albums.pop(key)]
    for song in songs + joined:
        song.metadata = dataclasses.replace(song.metadata, **changes)
    for song in joined:
        song.brought_in = True
    key = songs[0].metadata.album_key
    albums.setdefault(key, []).extend(songs + joined)


def _fill_years(album: Album) -> None:
    """Give songs without a year their Album's, when the others agree on one."""
    years = {s.metadata.year for s in album.songs if s.metadata.year}
    if len(years) != 1 or not album.title:
        return
    for song in album.songs:
        if not song.metadata.year:
            song.metadata = dataclasses.replace(song.metadata, year=min(years))
            song.year_filled_in = True


def _keep_best(album: Album) -> list[Song]:
    """Keep the best file of each song the Album has more than once: the same
    number and the same title. It gets what the library file knows about all of
    them. Returns the others."""
    if not album.title:
        return []
    same: dict[tuple[Any, ...], list[Song]] = defaultdict(list)
    for song in album.songs:
        title = song.metadata.title.casefold() or song.file.path
        same[*song.place, title].append(song)
    others = []
    album.songs = []
    for songs in same.values():
        best = max(songs, key=lambda s: s.quality)
        rest = [s for s in songs if s is not best]
        best.entries = best.entries + [e for s in rest for e in s.entries]
        album.songs.append(best)
        others += rest
    return others


def _set_apart(album: Album, there: SongsThere) -> None:
    """Take out the songs that Songelier has already. The others join the Album
    that is there, so they spell its artist as it does."""
    found = there.match([(s.file.path, s.metadata) for s in album.songs])
    pairs = list(zip(album.songs, found, strict=True))
    album.there = [(song, is_it) for song, is_it in pairs if is_it]
    album.songs = [song for song, is_it in pairs if not is_it]
    here = [s.metadata for s in there.album(album.all_songs[0].metadata)]
    if here and album.key not in {m.album_key for m in here}:
        artists = Counter(m.grouping_artist for m in here)
        artist = artists.most_common(1)[0][0]
        for song in album.all_songs:
            song.metadata = dataclasses.replace(song.metadata, album_artist=artist)
        album.key = album.all_songs[0].metadata.album_key


def _reasons(
    album: Album, same_title: list[Album], there: list[SongThere]
) -> list[str]:
    """What would put songs of this Album in the wrong place, next to those that
    are `there` already. A missing year or cover doesn't."""
    reasons = []
    for label, name in (
        ("title", "title"),
        ("artist", "artist"),
        ("album", "album"),
        ("track number", "track_number"),
    ):
        missing = [s.describe() for s in album.songs if not getattr(s.metadata, name)]
        if missing:
            reasons.append(f"No {label}: {some(missing)}")

    if album.title:
        here = [s.metadata for s in there]
        before = shared_numbers(here)
        shared = shared_numbers([*here, *(s.metadata for s in album.songs)])
        reasons += [reason for reason in shared if reason not in before]

    # Two artists can both have a "Greatest Hits". When both have a track 1
    # they are two Albums; when their numbers fit together, they are one.
    numbers = {s.place for s in album.songs if s.metadata.track_number}
    others = {
        other.artist
        for other in same_title
        if other is not album and not numbers & {s.place for s in other.all_songs}
    }
    if album.title and others:
        reasons.append(
            f"Other songs of this Album have another album artist: "
            f"{some(sorted(others))}"
        )
    return reasons


def _in_folder(path: str, folders: set[str]) -> bool:
    return any(str(parent) in folders for parent in PurePosixPath(path).parents)


def make_plan(
    files: list[ScannedFile],
    library: Mapping[str, Any] | None = None,
    skip_folders: Iterable[str] = (),
    skip_albums: Iterable[str] = (),
    there: SongsThere | None = None,
) -> Plan:
    """Work out the plan. `library` is what `read_library` gives; folders and
    Albums (by their key) to skip are the ones the Admin unticked, and `there`
    has the songs that Songelier has already, and how artists are spelled."""
    plan = Plan()
    there = there or SongsThere()
    left: dict[str, list[str]] = defaultdict(list)
    folders_with_cover = {f.folder for f in files if f.suffix in IMAGES}
    music = [f for f in files if f.suffix not in IMAGES]
    songs_there = library["songs"] if library else []
    entries = find_files(
        songs_there,
        {f.path: f.metadata.title if f.metadata else "" for f in music},
    )

    folders = set(skip_folders)
    coming: list[Song] = []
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
        _fix_tags(song)
        coming.append(song)

    there.names.moved_in(
        name for s in coming for name in (s.metadata.artist, s.metadata.album_artist)
    )
    albums: dict[str, list[Song]] = defaultdict(list)
    for song in coming:
        _correct_names(song, there.names)
        albums[song.metadata.album_key].append(song)

    matched = {id(entry) for known in entries.values() for entry in known}
    for entry in songs_there:
        if id(entry) not in matched and (reason := _reason_to_leave(None, entry)):
            left[reason].append(described(entry))

    _join_split(albums)
    by_title: dict[str, list[Album]] = defaultdict(list)
    skipped = set(skip_albums)
    for key, songs in albums.items():
        songs.sort(key=lambda s: (s.place[0], s.place[1] or 0, s.describe().lower()))
        album = Album(key, songs)
        if key in skipped:
            plan.left_out.append(album)
            continue
        left[DOUBLE].extend(s.file.path for s in _keep_best(album))
        _fill_years(album)
        _set_apart(album, there)
        (plan.albums if album.songs else plan.complete).append(album)
        by_title[album.title.strip().lower()].append(album)
    for album in plan.albums:
        same_title = by_title[album.title.strip().lower()]
        album.reasons = _reasons(
            album, same_title, there.album(album.all_songs[0].metadata)
        )
        plan.fixes.count(album)

    for albums_shown in (plan.albums, plan.complete, plan.left_out):
        albums_shown.sort(key=lambda a: (a.artist.lower(), a.title.lower()))
    plan.left_behind = {
        reason: sorted(left[reason], key=str.lower)
        for reason in (
            *(PROTECTED, FORMAT, UNREADABLE, NO_FILE, DOUBLE),
            *(PODCAST, VIDEO, AUDIOBOOK, STREAM),
        )
        if left[reason]
    }
    return plan
