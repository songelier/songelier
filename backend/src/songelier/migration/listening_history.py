"""Reading a song's listening history from the library file of iTunes or Music:
plays, dates, the rating and the mark."""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

from songelier.migration.itunes_library import song_id
from songelier.music.listening_history import SongHistory, latest
from songelier.storage.models import utcnow

# Nothing is older than iTunes itself. An earlier date is a clock that was wrong.
EARLIEST = datetime(2001, 1, 1)
MOST_PLAYS = 1_000_000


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
        history.last_played = latest(history.last_played, _date(entry, "Play Date UTC"))
        history.added_at = _earliest(history.added_at, _date(entry, "Date Added"))
        history.rating = history.rating or _stars(entry)
        history.mark = history.mark or _mark(entry)
    return history


def _earliest(a: datetime | None, b: datetime | None) -> datetime | None:
    return min((d for d in (a, b) if d), default=None)
