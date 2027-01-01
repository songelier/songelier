"""The end of a Migration, and its report: what came in, what didn't and why,
and what was put right. Every Admin can read it, also long afterwards."""

import shutil
from collections.abc import Iterator
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from songelier.errors import NotFound
from songelier.migration.playlists import (
    BroughtPlaylist,
    bring_playlists,
    inbox_tracks,
)
from songelier.migration.review import PlanOut
from songelier.migration.songs_there import BetterFile, join_songs_there
from songelier.music.tracks import metadata_of
from songelier.storage.audio_files import TrackMetadata
from songelier.storage.files import Storage
from songelier.storage.models import (
    Member,
    Migration,
    MigrationAlbum,
    MigrationFile,
    MigrationMatch,
    MigrationSong,
    Track,
    utcnow,
)

NOBODY = "a former Member"


class ArrivedAlbum(BaseModel):
    title: str
    artist: str
    songs: int


class Problem(BaseModel):
    song: str  # its path in the folder
    reason: str


class Replaced(BaseModel):
    """A song of the Watched folder whose file the other program replaced
    (ADR-0012), or would have: then `reason` says why it wasn't."""

    song: str  # as it is in Songelier
    path: str  # the new file in the folder
    reason: str | None = None


class Outcome(BaseModel):
    """What came of a Migration. With the names as they were at the end, as
    Members come and go."""

    started_by: str
    member: str | None  # whose Library it went into; None for nobody's
    albums: list[ArrivedAlbum]  # what is in the Collection now
    songs: int
    held_back: list[ArrivedAlbum]  # what went into the Admin's Inbox
    not_sent: list[ArrivedAlbum]  # by being stopped
    removed: bool  # stopped, and what had arrived was removed
    problems: list[Problem]
    no_cover: list[str]  # Albums
    no_year: list[str]
    playlists: list[BroughtPlaylist] = []
    there: int = 0  # songs that were there already, and joined the Library
    better: list[BetterFile] = []
    replaced: list[Replaced] = []  # their files, by the Watched folder's
    not_replaced: list[Replaced] = []


class PlaylistReport(BaseModel):
    """What came of a playlist in the library file."""

    name: str
    made: bool  # not when none of its songs came along
    songs: int
    waiting: list[str]  # songs still in the Inbox
    left_out: list[str]


class ReportOut(BaseModel):
    id: int
    folder: str
    watched: bool  # a round of the Watched folder
    status: str  # "done" or "stopped"
    started_at: datetime
    finished_at: datetime
    plan: PlanOut
    outcome: Outcome
    waiting: list[ArrivedAlbum]  # held back, and still in the Admin's Inbox
    playlists: list[PlaylistReport]


class FinishedMigration(BaseModel):
    """One in the list of earlier Migrations."""

    id: int
    folder: str
    watched: bool
    status: str
    finished_at: datetime
    started_by: str
    albums: int
    songs: int


def staging_name(migration_id: int) -> str:
    """Where its songs wait for the rest of their Album (`Storage.staging`)."""
    return f"migration-{migration_id}"


def finish(
    db: Session, storage: Storage, migration: Migration, *, removed: bool | None = None
) -> None:
    """End a Migration, keeping only its report. `removed` is given when it was
    stopped: whether what had arrived was removed again."""
    outcome = _outcome(db, migration, bool(removed))
    if not removed:
        outcome.replaced, outcome.not_replaced = _replaced(db, migration)
        outcome.better = join_songs_there(db, storage, migration)
        outcome.there = _count_there(db, migration)
        outcome.playlists = bring_playlists(db, migration)
    migration.outcome = outcome.model_dump(mode="json")
    migration.status = "done" if removed is None else "stopped"
    migration.finished_at = utcnow()
    migration.library = None
    # The songs go with the Albums.
    for table in (MigrationFile, MigrationAlbum, MigrationMatch):
        db.execute(delete(table).where(table.migration_id == migration.id))
    db.commit()
    shutil.rmtree(storage.staging(staging_name(migration.id)), ignore_errors=True)


def _replaced(
    db: Session, migration: Migration
) -> tuple[list[Replaced], list[Replaced]]:
    """The songs whose files a round of the Watched folder replaced, and those
    it didn't, with why."""
    replaced, not_replaced = [], []
    rows = db.execute(
        select(MigrationMatch, Track)
        .join(Track, Track.id == MigrationMatch.track_id)
        .where(
            MigrationMatch.migration_id == migration.id,
            MigrationMatch.replaced | MigrationMatch.not_replaced.is_not(None),
        )
        .order_by(Track.album_key, Track.disc_number, Track.track_number)
    )
    for match, track in rows:
        names = (track.artist, track.album, track.title)
        song = ": ".join(name for name in names if name)
        if match.replaced:
            replaced.append(Replaced(song=song, path=match.path))
        else:
            not_replaced.append(
                Replaced(song=song, path=match.path, reason=match.not_replaced)
            )
    return replaced, not_replaced


def _count_there(db: Session, migration: Migration) -> int:
    in_collection = (
        select(func.count())
        .select_from(MigrationMatch)
        .join(Track, Track.id == MigrationMatch.track_id)
        .where(
            MigrationMatch.migration_id == migration.id,
            ~MigrationMatch.replaced,
            Track.in_inbox.is_(False),
        )
    )
    return db.scalar(in_collection) or 0


def _outcome(db: Session, migration: Migration, removed: bool) -> Outcome:
    rows = db.execute(
        select(MigrationAlbum, MigrationSong)
        .join(MigrationSong, MigrationSong.album_id == MigrationAlbum.id)
        .where(MigrationAlbum.migration_id == migration.id)
        .order_by(MigrationAlbum.id, MigrationSong.id)
    )
    albums: dict[int, tuple[MigrationAlbum, list[MigrationSong]]] = {}
    for album, song in rows:
        albums.setdefault(album.id, (album, []))[1].append(song)

    member = db.get(Member, migration.member_id) if migration.member_id else None
    outcome = Outcome(
        started_by=migration.started_by.username if migration.started_by else NOBODY,
        member=member and member.username,
        albums=[],
        songs=0,
        held_back=[],
        not_sent=[],
        removed=removed,
        problems=[],
        no_cover=[],
        no_year=[],
    )
    for album, songs in albums.values():
        outcome.problems += [
            Problem(song=s.path, reason=s.problem) for s in songs if s.problem
        ]
        here = [TrackMetadata(**s.tags) for s in songs if not s.problem]
        if not here:
            continue
        summary = ArrivedAlbum(title=album.title, artist=album.artist, songs=len(here))
        if removed or album.arrived_at is None:
            outcome.not_sent.append(summary)
            continue
        if album.held:
            outcome.held_back.append(summary)
            continue
        outcome.albums.append(summary)
        outcome.songs += len(here)
        if album.completes:  # the songs that were there have those
            continue
        name = f"{album.artist}: {album.title}"
        if not any(tags.has_artwork for tags in here):
            outcome.no_cover.append(name)
        if not any(tags.year for tags in here):
            outcome.no_year.append(name)
    return outcome


def finished(db: Session) -> list[FinishedMigration]:
    """Earlier Migrations, the latest first."""
    outcome = Migration.outcome
    rows = db.execute(
        select(
            Migration.id,
            Migration.folder,
            Migration.watched,
            Migration.status,
            Migration.finished_at,
            outcome["started_by"].as_string().label("started_by"),
            func.json_array_length(outcome, "$.albums").label("albums"),
            outcome["songs"].as_integer().label("songs"),
        )
        .where(Migration.finished_at.is_not(None))
        .order_by(Migration.id.desc())
    )
    return [FinishedMigration(**row._mapping) for row in rows]


def _waiting(db: Session, migration: Migration) -> list[ArrivedAlbum]:
    """Albums it held back that nobody has added or discarded yet, by the tags
    they have now."""
    tracks = db.scalars(
        select(Track).where(Track.migration_id == migration.id, Track.in_inbox)
    )
    albums: dict[str, ArrivedAlbum] = {}
    for track in tracks:
        artist = metadata_of(track).grouping_artist
        album = albums.setdefault(
            track.album_key, ArrivedAlbum(title=track.album, artist=artist, songs=0)
        )
        album.songs += 1
    return sorted(albums.values(), key=lambda a: (a.artist.lower(), a.title.lower()))


def _playlists(db: Session, playlists: list[BroughtPlaylist]) -> list[PlaylistReport]:
    """The playlists as they are now: songs that waited in the Inbox may have
    been added or discarded since."""
    tracks = inbox_tracks(db, playlists)
    out = []
    for playlist in playlists:
        waiting, left_out, added = [], [], 0
        for song in playlist.missing:
            in_inbox = tracks.get(song.inbox_track_id or 0)
            if in_inbox is None:  # never came along, or discarded
                left_out.append(song.song)
            elif in_inbox:
                waiting.append(song.song)
            else:
                added += 1
        out.append(
            PlaylistReport(
                name=playlist.name,
                made=playlist.made,
                songs=playlist.songs + added,
                waiting=waiting,
                left_out=left_out,
            )
        )
    return out


def report_of(db: Session, migration: Migration) -> ReportOut:
    """The report, or NotFound while there is none."""
    if migration.finished_at is None or not migration.plan or not migration.outcome:
        raise NotFound("There is a report once this Migration is done.")
    outcome = Outcome.model_validate(migration.outcome)
    return ReportOut(
        id=migration.id,
        folder=migration.folder,
        watched=migration.watched,
        status=migration.status,
        started_at=migration.created_at,
        finished_at=migration.finished_at,
        plan=PlanOut.model_validate(migration.plan),
        outcome=outcome,
        waiting=_waiting(db, migration),
        playlists=_playlists(db, outcome.playlists),
    )


def as_text(report: ReportOut) -> str:
    """The report as a file to keep."""
    return "\n".join(_lines(report)) + "\n"


def _lines(report: ReportOut) -> Iterator[str]:
    plan, outcome = report.plan, report.outcome

    def part(title: str, lines: list[str]) -> Iterator[str]:
        if lines:
            yield from ("", "", f"{title} ({len(lines)})", "-" * len(title), *lines)

    def albums(some: list[ArrivedAlbum]) -> list[str]:
        return [
            f"{a.artist or 'No artist'}: {a.title or 'No album'}, {_songs(a.songs)}"
            for a in some
        ]

    if report.watched:
        yield f"The Watched folder {report.folder}"
        yield f"Held-back Albums go into the Inbox of {outcome.started_by}"
    else:
        yield f"Migration of the folder {report.folder}"
        yield f"Started by {outcome.started_by}, {report.started_at:%Y-%m-%d}"
    ended = "Done" if report.status == "done" else "Stopped"
    yield f"{ended} {report.finished_at:%Y-%m-%d}"
    if outcome.removed:
        yield "What had arrived was removed again."
    else:
        library = f" and in the Library of {outcome.member}" if outcome.member else ""
        yield (
            f"{_songs(outcome.songs)} in {len(outcome.albums)} Albums are in the"
            f" Collection{library}."
            if outcome.songs
            else "No new songs came in."
        )

        if outcome.there:
            yield (
                f"{_songs(outcome.there)} were in the Collection already, and were"
                " not sent again."
            )

    yield from part(
        "Songs whose file was replaced by a better one",
        [f"{r.song} ({r.path})" for r in outcome.replaced],
    )
    yield from part(
        "New files that did not replace a song's",
        [f"{r.song}: {r.reason} ({r.path})" for r in outcome.not_replaced],
    )
    where = "in the folder" if report.watched else "on the computer"
    yield from part(
        f"Songs whose file {where} looks better than the one kept",
        [f"{b.song}: {b.why} ({b.path})" for b in outcome.better],
    )
    yield from part(
        "Songs that could not be moved",
        [f"{p.song}: {p.reason}" for p in outcome.problems],
    )
    yield from part("Albums that were not moved", albums(outcome.not_sent))
    yield from part(
        f"Still waiting in the Inbox of {outcome.started_by}", albums(report.waiting)
    )
    yield from part("Playlists", [_playlist_line(p) for p in report.playlists])
    yield from part(
        "Songs left out of playlists",
        [f"{p.name}: {song}" for p in report.playlists for song in p.left_out],
    )
    yield from part(
        "Held back",
        [
            f"{a.artist or 'No artist'}: {a.title or 'No album'}, {_songs(a.songs)}."
            f" {'. '.join(a.reasons)}"
            for a in plan.albums
            if a.reasons
        ],
    )
    yield from part(
        "Left out",
        [f"{a.artist}: {a.title}, {_songs(a.songs)}" for a in plan.skipped_albums],
    )
    yield from part("Albums without a cover", outcome.no_cover)
    yield from part("Albums without a year", outcome.no_year)
    yield from part("Names put right", [f"{t.old} -> {t.new}" for t in plan.tidied])
    yield from part(
        "Artists' names corrected",
        [f"{n.old} -> {n.new}, {_songs(n.songs)}" for n in plan.names if not n.kept],
    )
    yield from part(
        "Split Albums brought together",
        [f"{a.album}, {_songs(a.songs)} brought in" for a in plan.joined],
    )
    yield from part(
        "Albums whose songs all got the same year",
        [f"{a.album}, {_songs(a.songs)}" for a in plan.years],
    )
    for left in plan.left_behind:
        yield from part(f"Left behind: {left.reason}", left.names)
    if plan.history:
        yield from part("Left behind: Smart playlists", plan.history.smart_playlists)
    yield from part("Albums that came in", albums(outcome.albums))


def _playlist_line(playlist: PlaylistReport) -> str:
    if not playlist.made:
        return f"{playlist.name}: not made, as none of its songs came along"
    waiting = len(playlist.waiting)
    return f"{playlist.name}: {_songs(playlist.songs)}" + (
        f", and {waiting} to come from the Inbox" if waiting else ""
    )


def _songs(count: int) -> str:
    return f"{count} song" if count == 1 else f"{count} songs"
