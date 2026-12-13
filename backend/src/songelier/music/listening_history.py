"""The listening history that comes along with a song in a Migration, and how it joins
what the Member's Library has already. Reading it from the library file is in
`migration/listening_history.py`."""

from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.storage.models import LibraryEntry, MigratedPlays, Track, utcnow


class SongHistory(BaseModel):
    """What the library file knows about one song. It can have the song more
    than once, so the plays are kept by its id for each."""

    songs: list[str] = []  # all its ids in the library file
    plays: dict[str, int] = {}
    last_played: datetime | None = None
    added_at: datetime | None = None
    rating: int = 0  # stars, only those the person gave
    mark: str | None = None  # "loved" or "disliked"


def latest(a: datetime | None, b: datetime | None) -> datetime | None:
    return max((d for d in (a, b) if d), default=None)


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
    entry.last_played = latest(entry.last_played, history.last_played)
    entry.added_at = min(entry.added_at, history.added_at or entry.added_at)
    entry.rating = entry.rating or history.rating
    entry.mark = entry.mark or history.mark
