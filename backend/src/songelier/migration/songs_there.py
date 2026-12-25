"""Which songs of a Migration Songelier has already (ADR-0001). They aren't sent
again: at the end of the Migration they join the Member's Library instead.
"""

import logging
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.music.artist_names import ArtistNames
from songelier.music.listening_history import SongHistory, add_with_history
from songelier.music.tag_warnings import spelling_key
from songelier.music.tracks import metadata_of
from songelier.storage.audio_files import LOSSLESS, TrackMetadata
from songelier.storage.files import Storage
from songelier.storage.models import Migration, MigrationMatch, Track

log = logging.getLogger(__name__)

# The same recording differs less than this in length, even in another format.
SAME_LENGTH = 2.0  # seconds
# Bitrates closer than this don't tell which file is better: they are worked
# out from the size of the file, which has the cover in it.
CLEARLY_MORE = 1.3


@dataclass(frozen=True)
class SongThere:
    track_id: int
    metadata: TrackMetadata
    # Where it was in the folder, if it came with a Migration.
    source_path: str | None = None
    in_inbox: bool = False  # held back, and still waiting


class SongsThere:
    """The songs in the Collection, and those a Migration held back that still
    wait in an Inbox."""

    def __init__(
        self, songs: Iterable[SongThere] = (), keep_names: Iterable[str] = ()
    ) -> None:
        """`keep_names` are the artists' names that aren't corrected."""
        songs = list(songs)
        self.names = ArtistNames(
            (
                name
                for song in songs
                if not song.in_inbox
                for name in (song.metadata.artist, song.metadata.album_artist)
            ),
            keep_names,
        )
        self._by_source: dict[str, SongThere] = {}
        self._albums: dict[tuple[str, str], list[SongThere]] = defaultdict(list)
        for song in songs:
            if song.source_path:
                self._by_source.setdefault(song.source_path, song)
            if not song.in_inbox and song.metadata.album.strip():
                self._albums[self._key(song.metadata)].append(song)

    def _key(self, metadata: TrackMetadata) -> tuple[str, str]:
        title = metadata.album.strip().lower()
        return title, self.names.key(metadata.grouping_artist)

    def album(self, metadata: TrackMetadata) -> list[SongThere]:
        """The songs of the Album that a song with these tags belongs to, also
        when its artist is spelled in another way here."""
        return self._albums.get(self._key(metadata), [])

    def match(
        self, songs: Sequence[tuple[str, TrackMetadata]]
    ) -> list[SongThere | None]:
        """What each song of an Album, given by its path and tags, is here. No
        two are the same one.

        A song that came from the same place is that song, whatever its tags
        have become here. Otherwise it is the one with the same number in the
        same Album, unless both title and length say it is another song; and
        one with that title and length, as its number may have been put right.
        """
        found: list[SongThere | None] = []
        for path, metadata in songs:
            there = self._by_source.get(path)
            same = there is not None and _same_length(metadata, there.metadata)
            found.append(there if same else None)
        taken = {there.track_id for there in found if there}
        for is_it in (_same_number, _same_song):
            for n, (_, metadata) in enumerate(songs):
                if found[n] is not None:
                    continue
                for there in self.album(metadata):
                    if there.track_id not in taken and is_it(metadata, there.metadata):
                        found[n] = there
                        taken.add(there.track_id)
                        break
        return found


def _same_length(a: TrackMetadata, b: TrackMetadata) -> bool:
    return abs(a.seconds - b.seconds) <= SAME_LENGTH


def _same_title(a: TrackMetadata, b: TrackMetadata) -> bool:
    x, y = spelling_key(a.title), spelling_key(b.title)
    # A title of signs alone has no such key.
    return x == y if x or y else a.title.strip() == b.title.strip()


def _same_number(a: TrackMetadata, b: TrackMetadata) -> bool:
    return (
        a.track_number is not None
        and (a.disc_number or 1, a.track_number) == (b.disc_number or 1, b.track_number)
        and (_same_title(a, b) or _same_length(a, b))
    )


def _same_song(a: TrackMetadata, b: TrackMetadata) -> bool:
    if not a.title or not _same_title(a, b):
        return False
    return _same_length(a, b) or a.track_number is None or b.track_number is None


def songs_there(db: Session, keep_names: Iterable[str] = ()) -> SongsThere:
    tracks = db.scalars(
        select(Track)
        .where(Track.in_inbox.is_(False) | Track.migration_id.is_not(None))
        # One in the Collection rather than one that waits.
        .order_by(Track.in_inbox, Track.id)
    )
    return SongsThere(
        (SongThere(t.id, metadata_of(t), t.source_path, t.in_inbox) for t in tracks),
        keep_names,
    )


class BetterFile(BaseModel):
    """A song whose file in the folder looks better than the one kept."""

    song: str
    path: str  # in the folder
    why: str


def join_songs_there(
    db: Session, storage: Storage, migration: Migration
) -> list[BetterFile]:
    """Put the songs that were there already in the Member's Library, with their
    history. Which of them have a better file in the folder.

    Saved in portions, as it can be thousands: doing one again changes nothing.
    """
    better = []
    rows = db.execute(
        select(MigrationMatch, Track)
        .join(Track, Track.id == MigrationMatch.track_id)
        .where(
            MigrationMatch.migration_id == migration.id,
            # A round of the Watched folder has said what came of those.
            ~MigrationMatch.replaced,
            MigrationMatch.not_replaced.is_(None),
        )
        .order_by(MigrationMatch.id)
    ).all()
    for n, (match, track) in enumerate(rows, start=1):
        if track.in_inbox:  # it goes into a Library when it is added
            continue
        if migration.member_id is not None:
            history = SongHistory(**match.history)
            add_with_history(db, migration.member_id, track, history)
        if why := _why_better(match, track, storage.music_file(track.path)):
            names = (track.artist, track.album, track.title)
            song = ": ".join(name for name in names if name)
            better.append(BetterFile(song=song, path=match.path, why=why))
        if n % 100 == 0:
            db.commit()
    db.commit()
    return better


def _why_better(match: MigrationMatch, track: Track, file: Path) -> str | None:
    if (match.codec in LOSSLESS) != (track.codec in LOSSLESS):
        if match.codec in LOSSLESS:
            return f"{match.codec.upper()} instead of {track.codec.upper()}"
        return None
    if match.codec in LOSSLESS or not match.seconds or not track.seconds:
        return None
    try:
        size = file.stat().st_size
    except OSError:
        log.warning("A file of the Collection can't be reached: %s", track.path)
        return None
    here = size * 8 / track.seconds / 1000
    coming = match.size * 8 / match.seconds / 1000
    if coming <= here * CLEARLY_MORE:
        return None
    return f"About {coming:.0f} kbit/s instead of {here:.0f}"
