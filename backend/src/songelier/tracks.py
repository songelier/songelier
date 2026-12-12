"""Finding Tracks of the Collection by id, and deleting Tracks."""

from collections.abc import Iterable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.models import Track
from songelier.storage import Storage


def collection_track(db: Session, track_id: int) -> Track | None:
    """A Track of the Collection; None for an unknown id or an Inbox Track."""
    track = db.get(Track, track_id)
    return None if track is None or track.in_inbox else track


def collection_tracks(db: Session, ids: list[int]) -> list[Track]:
    """Tracks of the Collection, in the order asked; 404 if any isn't one."""
    found = {
        t.id: t
        for t in db.scalars(
            select(Track).where(Track.id.in_(ids), Track.in_inbox.is_(False))
        )
    }
    if len(found) != len(set(ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not in the Collection.")
    return [found[i] for i in dict.fromkeys(ids)]


def delete_tracks(db: Session, storage: Storage, tracks: Iterable[Track]) -> None:
    """Delete Tracks, of the Collection or an Inbox, with their files and
    cached conversions. The database deletes the rest: Library, Playlist and
    search entries.

    Each Track's row goes first, committed: if the app stops midway, the worst
    left behind is a file nothing points to, never a song whose file is gone."""
    for track in tracks:
        track_id, path, in_inbox = track.id, track.path, track.in_inbox
        db.delete(track)
        db.commit()
        if in_inbox:
            storage.discard_from_inbox(path)
        else:
            storage.delete_from_music_folder(path)
            storage.forget_conversions(track_id)
