"""The listening history a Migration brings along with a song: plays, dates,
the rating and the mark, from the library file of iTunes or Music."""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.migration.itunes_library import song_id
from songelier.models import LibraryEntry, MigratedPlays, Track, utcnow

# Nothing is older than iTunes itself. An earlier date is a clock that was wrong.
EARLIEST = datetime(2001, 1, 1)
MOST_PLAYS = 1_000_000


class SongHistory(BaseModel):
    """What the library file knows about one song. It can have the song more
    than once, so the plays are kept by its id for each."""

    songs: list[str] = []  # all its ids in the library file
    plays: dict[str, int] = {}
    last_played: datetime | None = None
    added_at: datetime | None = None
    rating: int = 0  # stars, only those the person gave
    mark: str | None = None  # "loved" or "disliked"


def _date(entry: Mapping[str, Any], key: str) -> datetime | None:
    try:
        date = datetime.fromisoformat(str(entry.get(key, "")))
    except ValueError:
        return None
    if date.tzinfo:
        date = date.astimezone(UTC).replace(tzinfo=None)
    return date if EARLIEST <= date <= utcnow() else None


def _plays(entry: Mapping[str, Any]) -> int:
    count = entry.get("Play Count")
    return min(count, MOST_PLAYS) if isinstance(count, int) and count > 0 else 0


def _stars(entry: Mapping[str, Any]) -> int:
    """iTunes also makes ratings up, from those of the rest of the Album. It
    counts to 100, and half a star becomes a whole one."""
    rating = entry.get("Rating")
    if entry.get("Rating Computed") or not isinstance(rating, int):
        return 0
    return min(max((rating + 10) // 20, 0), 5)


def _mark(entry: Mapping[str, Any]) -> str | None:
    if entry.get("Loved") or entry.get("Favorited"):
        return "loved"
    return "disliked" if entry.get("Disliked") else None


def history_of(entries: Iterable[Mapping[str, Any]]) -> SongHistory:
    """The history of a song from all its entries in the library file. Of
    several ratings the first counts."""
    history = SongHistory()
    for entry in entries:
        key = song_id(entry)
        history.songs.append(key)
        if plays := _plays(entry):
            history.plays[key] = history.plays.get(key, 0) + plays
        history.last_played = _latest(
            history.last_played, _date(entry, "Play Date UTC")
        )
        history.added_at = _earliest(history.added_at, _date(entry, "Date Added"))
        history.rating = history.rating or _stars(entry)
        history.mark = history.mark or _mark(entry)
    return history


def _latest(a: datetime | None, b: datetime | None) -> datetime | None:
    return max((d for d in (a, b) if d), default=None)


def _earliest(a: datetime | None, b: datetime | None) -> datetime | None:
    return min((d for d in (a, b) if d), default=None)


def add_with_history(
    db: Session, member_id: int, track: Track, history: SongHistory
) -> None:
    """Put a Track in a Member's Library with its history. If it is there
    already, the two are joined: what the Member rated or marked here stays, and
    plays that came with an earlier Migration aren't counted again. Not
    committed."""
    entry = db.get(LibraryEntry, (member_id, track.id))
    if entry is None:
        entry = LibraryEntry(
            member_id=member_id, track_id=track.id, rating=0, plays=0, added_at=utcnow()
        )
        db.add(entry)
        db.flush()
    counted = {
        row.song: row
        for row in db.scalars(
            select(MigratedPlays).where(
                MigratedPlays.member_id == member_id,
                MigratedPlays.track_id == track.id,
            )
        )
    }
    for song, plays in history.plays.items():
        row = counted.get(song)
        if row is None:
            row = MigratedPlays(
                member_id=member_id, track_id=track.id, song=song, plays=0
            )
            db.add(row)
        entry.plays += max(plays - row.plays, 0)
        row.plays = max(plays, row.plays)
    entry.last_played = _latest(entry.last_played, history.last_played)
    entry.added_at = min(entry.added_at, history.added_at or entry.added_at)
    entry.rating = entry.rating or history.rating
    entry.mark = entry.mark or history.mark
