"""The plan of a Migration as the Admin reviews it. It is kept with the Migration
once the sending begins, as a part of its report."""

from typing import Any

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.migration.listening_history import history_of
from songelier.migration.plan import Album, Plan, ScannedFile, make_plan
from songelier.migration.playlists import own_lists
from songelier.migration.songs_there import songs_there
from songelier.storage.audio_files import TrackMetadata
from songelier.storage.models import Migration, MigrationFile


class AlbumOut(BaseModel):
    key: str
    title: str
    artist: str
    songs: int  # those to send
    there: int = 0  # those that Songelier has already, and aren't sent
    in_inbox: int = 0  # of those, the ones that still wait in an Inbox
    size: int
    reasons: list[str]  # why it is held back, if it is


class FolderOut(BaseModel):
    path: str
    songs: int  # in it and the folders below


class Left(BaseModel):
    reason: str
    names: list[str]


class TidiedOut(BaseModel):
    old: str
    new: str
    songs: int


class RenamedOut(TidiedOut):
    kept: bool  # stays as it was: the Admin switched the correction off


class FixedAlbum(BaseModel):
    album: str
    songs: int


class History(BaseModel):
    """What the library file knows about the songs that come along, or are here
    already."""

    played: int
    rated: int
    marked: int  # loved or disliked
    playlists: list[str]
    smart_playlists: list[str]


class PlanOut(BaseModel):
    songs: int
    size: int
    albums: list[AlbumOut]
    complete_albums: list[AlbumOut] = []  # nothing to send: all there already
    skipped_albums: list[AlbumOut]
    folders: list[FolderOut]
    left_behind: list[Left]
    other_files: int
    tidied: list[TidiedOut]
    names: list[RenamedOut] = []  # artists
    genres_cleared: int
    years: list[FixedAlbum]
    joined: list[FixedAlbum]  # Albums that were split, and the songs brought in
    no_cover: int  # Albums
    no_year: int
    history: History | None


def work_out(db: Session, migration: Migration) -> tuple[list[ScannedFile], Plan]:
    """The files the scan found, and the plan made of them."""
    rows = db.execute(
        select(
            MigrationFile.path,
            MigrationFile.size,
            MigrationFile.tags,
            MigrationFile.has_video,
        ).where(MigrationFile.migration_id == migration.id)
    )
    files = [
        ScannedFile(path, size, TrackMetadata(**tags) if tags else None, has_video)
        for path, size, tags, has_video in rows
    ]
    made = make_plan(
        files,
        migration.library,
        migration.skip_folders,
        migration.skip_albums,
        songs_there(db, migration.keep_names),
    )
    return files, made


def plan_out(migration: Migration, files: list[ScannedFile], made: Plan) -> PlanOut:
    def albums(some: list[Album]) -> list[AlbumOut]:
        return [
            AlbumOut(
                key=a.key,
                title=a.title,
                artist=a.artist,
                songs=len(a.songs),
                there=len(a.there),
                in_inbox=sum(is_it.in_inbox for _, is_it in a.there),
                size=a.size,
                reasons=a.reasons,
            )
            for a in some
        ]

    fixes, library = made.fixes, migration.library
    new_albums = [a for a in made.albums if not a.there]
    return PlanOut(
        songs=len(made.songs),
        size=sum(a.size for a in made.albums),
        albums=albums(made.albums),
        complete_albums=albums(made.complete),
        skipped_albums=albums(made.left_out),
        folders=_folders(files),
        left_behind=[Left(reason=r, names=n) for r, n in made.left_behind.items()],
        other_files=migration.other_files,
        tidied=[
            TidiedOut(old=old, new=new, songs=n)
            for (old, new), n in sorted(fixes.tidied.items())
        ],
        names=[
            RenamedOut(old=old, new=new, songs=n, kept=kept)
            for (old, new), n, kept in sorted(
                [(*item, False) for item in fixes.names.items()]
                + [(*item, True) for item in fixes.names_kept.items()],
                key=lambda row: (row[0][1].lower(), row[0][0]),
            )
        ],
        genres_cleared=fixes.genres_cleared,
        years=[FixedAlbum(album=a, songs=n) for a, n in sorted(fixes.years.items())],
        joined=[FixedAlbum(album=a, songs=n) for a, n in sorted(fixes.joined.items())],
        no_cover=sum(
            not any(s.metadata.has_artwork for s in a.songs) for a in new_albums
        ),
        no_year=sum(not any(s.metadata.year for s in a.songs) for a in new_albums),
        history=_history(library, made) if library else None,
    )


def _folders(files: list[ScannedFile]) -> list[FolderOut]:
    """Every folder with songs in or below it."""
    counts: dict[str, int] = {}
    for file in files:
        if file.metadata is None:
            continue
        folder = file.folder
        while folder:
            counts[folder] = counts.get(folder, 0) + 1
            folder = folder.rpartition("/")[0]
    return [FolderOut(path=p, songs=n) for p, n in sorted(counts.items())]


def _history(library: dict[str, Any], made: Plan) -> History:
    coming = made.songs + [song for song, _ in made.there]
    songs = [history_of(s.entries) for s in coming]
    return History(
        played=sum(bool(s.plays) for s in songs),
        rated=sum(bool(s.rating) for s in songs),
        marked=sum(bool(s.mark) for s in songs),
        playlists=[p["name"] for p in own_lists(library)],
        smart_playlists=[p["name"] for p in library["playlists"] if p["smart"]],
    )
