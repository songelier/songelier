"""The Inbox: where songs wait, privately, until the Member who Imported them
discards the junk and adds the rest to the Collection (ADR-0005). That files them in
the music folder and puts them in the Member's Library.
"""

from collections import defaultdict
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.errors import Conflict, NotFound
from songelier.jobs import UNDER_WAY, JobContext, Worker, handles
from songelier.music.artist_names import ArtistNames
from songelier.music.listening_history import SongHistory, add_with_history
from songelier.music.playlists import fill_gaps
from songelier.music.tag_warnings import album_warnings, track_warnings
from songelier.music.tags import TagChanges, TaggedTrack, editable_tags, retag
from songelier.music.tracks import delete_tracks, metadata_of
from songelier.storage.files import Storage
from songelier.storage.models import (
    Job,
    Member,
    Migration,
    Track,
    WaitingHistory,
    utcnow,
)


class InboxTrack(TaggedTrack):
    seconds: float
    source_name: str
    warnings: list[str]


class InboxAlbum(BaseModel):
    album: str
    artist: str
    compilation: bool
    held_back: bool  # by a Migration
    for_member: str | None  # whose Library a held-back one goes into, if any
    warnings: list[str]
    tracks: list[InboxTrack]


class Inbox(BaseModel):
    count: int
    albums: list[InboxAlbum]


def _inbox_tracks(db: Session, member: Member) -> list[Track]:
    return list(
        db.scalars(
            select(Track).where(Track.in_inbox, Track.imported_by_id == member.id)
        )
    )


def album_importers(db: Session, key: str) -> list[str]:
    """Who brought an Album into the Collection already, if anyone."""
    names = db.execute(
        select(Member.username)
        .select_from(Track)
        .outerjoin(Member, Track.imported_by_id == Member.id)
        .where(Track.album_key == key, Track.in_inbox.is_(False))
        .distinct()
    ).scalars()
    return sorted({name or "a former Member" for name in names})


def collection_artists(db: Session) -> ArtistNames:
    """How the Collection spells its artists and album artists."""
    rows = db.execute(
        select(Track.artist, Track.album_artist).where(Track.in_inbox.is_(False))
    )
    return ArtistNames(name for row in rows for name in row)


def inbox_of(db: Session, member: Member) -> Inbox:
    """The Member's Inbox, grouped by Album, with warnings about likely junk.
    An Album held back by a Migration isn't mixed with one Imported."""
    tracks = _inbox_tracks(db, member)
    groups: dict[tuple[str, int | None], list[Track]] = defaultdict(list)
    album_titles: dict[str, set[str]] = defaultdict(set)
    for track in tracks:
        groups[track.album_key, track.migration_id].append(track)
        metadata = metadata_of(track)
        album_titles[metadata.album.strip().lower()].add(metadata.grouping_artist)

    known = collection_artists(db)
    whose = {
        migration_id: username
        for migration_id, username in db.execute(
            select(Migration.id, Member.username).join(
                Member, Member.id == Migration.member_id
            )
        )
    }
    albums = []
    for (key, migration_id), group in groups.items():
        group.sort(
            key=lambda t: (t.disc_number or 1, t.track_number or 0, t.title.lower())
        )
        first = metadata_of(group[0])
        albums.append(
            InboxAlbum(
                album=first.album,
                artist=first.grouping_artist,
                compilation=first.compilation,
                held_back=migration_id is not None,
                for_member=whose.get(migration_id) if migration_id else None,
                warnings=album_warnings(
                    [metadata_of(t) for t in group],
                    other_album_artists=album_titles[first.album.strip().lower()]
                    - {first.grouping_artist},
                    imported_by=album_importers(db, key) if first.album else [],
                    in_collection=known.in_collection,
                ),
                tracks=[
                    InboxTrack(
                        **editable_tags(t),
                        seconds=t.seconds,
                        source_name=t.source_name,
                        warnings=track_warnings(metadata_of(t)),
                    )
                    for t in group
                ],
            )
        )
    albums.sort(key=lambda a: (a.artist.lower(), a.album.lower()))
    return Inbox(count=len(tracks), albums=albums)


def chosen_tracks(db: Session, member: Member, ids: list[int]) -> list[Track]:
    """The selected Tracks, which must all be in this Member's Inbox, and not
    on their way out of it."""
    tracks = [t for t in _inbox_tracks(db, member) if t.id in set(ids)]
    if len(tracks) != len(set(ids)):
        raise NotFound("Not in your Inbox.")
    adding = db.scalars(
        select(Job).where(
            Job.member_id == member.id,
            Job.kind == "add_to_collection",
            Job.status.in_(UNDER_WAY),
        )
    )
    if any(set(ids) & set(job.payload["track_ids"]) for job in adding):
        raise Conflict("These songs are being added to the Collection.")
    return tracks


def discard(db: Session, storage: Storage, member: Member, ids: list[int]) -> int:
    """Throw Tracks in the Inbox away, files and all; how many."""
    tracks = chosen_tracks(db, member, ids)
    delete_tracks(db, storage, tracks)
    return len(tracks)


def start_adding(db: Session, worker: Worker, member: Member, ids: list[int]) -> Job:
    """Add Inbox Tracks to the Collection and the Member's Library. A job
    moves the files. Jobs run one at a time in order, so tag edits made
    before this are saved first."""
    tracks = chosen_tracks(db, member, ids)
    tracks.sort(key=lambda t: (t.album_key, t.disc_number or 1, t.track_number or 0))
    payload = {"track_ids": [t.id for t in tracks]}
    return worker.submit(db, "add_to_collection", payload, member_id=member.id)


@handles("add_to_collection")
def run_add_to_collection(context: JobContext) -> None:
    """File each Track in the music folder and put it in the Library: the
    Member's own, or for one that a Migration held back, that of whom it is for.

    Where a file is going is saved in the job before it moves, and cleared
    once the Track is added, so a move cut off by a restart is finished then.
    """
    job, db, storage = context.job, context.db, context.storage
    member_id = job.member_id
    assert member_id is not None
    ids: list[int] = job.payload["track_ids"]
    result: dict[str, Any] = dict(job.result or {"added": 0})
    target: str | None = result.pop("moving", None)
    for n, track_id in enumerate(ids[job.done :], start=job.done + 1):
        track = db.get(Track, track_id)
        if track and track.in_inbox and track.imported_by_id == member_id:
            if target is None:
                target = storage.new_path(
                    track.path, metadata_of(track), Path(track.source_name).stem
                )
                context.progress(n - 1, len(ids), {**result, "moving": target})
            storage.move_to_music_folder(track.path, target)
            track.path = target
            track.in_inbox = False
            goes_to = member_id
            history = SongHistory()
            if track.migration_id is not None:
                goes_to = db.get_one(Migration, track.migration_id).member_id
                if waiting := db.get(WaitingHistory, track.id):
                    history = SongHistory(**waiting.history)
                    db.delete(waiting)
            track.imported_at = history.added_at or utcnow()
            if goes_to is not None:
                add_with_history(db, goes_to, track, history)
                fill_gaps(db, goes_to, dict.fromkeys(history.songs, track.id))
            result["added"] += 1
        target = None
        context.progress(n, len(ids), result)


def start_edit(
    db: Session, worker: Worker, member: Member, ids: list[int], changes: TagChanges
) -> Job:
    """Fix the tags of Inbox Tracks: one, or several at once (such as a
    whole Album). A job writes them into the files."""
    given = changes.given()
    tracks = chosen_tracks(db, member, ids)
    payload = {"track_ids": [t.id for t in tracks], "changes": given}
    return worker.submit(db, "edit_tags", payload, member_id=member.id)


@handles("edit_tags")
def run_edit_tags(context: JobContext) -> None:
    """Write the changes into each file, then read the file back, so the
    database shows what the file says. Tracks that left the Inbox meanwhile
    (discarded or added to the Collection) are left alone."""
    job, db, storage = context.job, context.db, context.storage
    ids: list[int] = job.payload["track_ids"]
    changes: dict[str, Any] = job.payload["changes"]
    edited = 0
    for n, track_id in enumerate(ids, start=1):
        track = db.get(Track, track_id)
        if track and track.in_inbox and track.imported_by_id == job.member_id:
            retag(storage.inbox_file(track.path), track, changes)
            edited += 1
        context.progress(n, len(ids), {"edited": edited})
