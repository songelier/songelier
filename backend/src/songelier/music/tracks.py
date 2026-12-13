"""Finding Tracks of the Collection by id, what their tags say, and deleting
Tracks."""

import dataclasses
from collections.abc import Iterable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.errors import NotFound
from songelier.storage.audio_files import TrackMetadata
from songelier.storage.files import Storage
from songelier.storage.models import Track


def metadata_of(track: Track) -> TrackMetadata:
    return TrackMetadata(
        **{f.name: getattr(track, f.name) for f in dataclasses.fields(TrackMetadata)}
    )


def columns_of(metadata: TrackMetadata) -> dict[str, Any]:
    """What a Track keeps of its file's tags."""
    return {**dataclasses.asdict(metadata), "album_key": metadata.album_key}


def collection_track(db: Session, track_id: int) -> Track | None:
    """A Track of the Collection; None for an unknown id or an Inbox Track."""
    track = db.get(Track, track_id)
    return None if track is None or track.in_inbox else track


def collection_ids(db: Session, ids: Iterable[int]) -> set[int]:
    """The ids given, which must all be Tracks of the Collection: else NotFound."""
    wanted = set(ids)
    found = set(
        db.scalars(
            select(Track.id).where(Track.id.in_(wanted), Track.in_inbox.is_(False))
        )
    )
    if found != wanted:
        raise NotFound("Not in the Collection.")
    return found


def collection_tracks(db: Session, ids: list[int]) -> list[Track]:
    """Tracks of the Collection, in the order asked; NotFound if any isn't one."""
    wanted = collection_ids(db, ids)
    found = {t.id: t for t in db.scalars(select(Track).where(Track.id.in_(wanted)))}
    return [found[i] for i in dict.fromkeys(ids) if i in found]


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
            storage.transcode_cache.forget(track_id)
