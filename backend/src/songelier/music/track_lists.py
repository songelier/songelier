"""Song, Album and artist lists shown to a Member: their Library or the
whole Collection.

All are made from Tracks in the Collection (never Inbox Tracks), with the
Member's own data alongside: whether the Track is in their Library, their
rating and play count. There is no Album table: an Album is the Tracks that
share an album key (album title and album artist, lower-cased and trimmed),
and an artist is the album artist part of that key, as in desktop music
players.
"""

import re
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field
from sqlalchemy import (
    ColumnElement,
    Select,
    String,
    and_,
    case,
    column,
    func,
    or_,
    select,
    table,
    text,
)
from sqlalchemy.orm import Session

from songelier.storage.audio_files import COMPILATIONS
from songelier.storage.models import LibraryEntry, Member, Track, utcnow

# The most songs one request may name: far more than a person picks by hand, and
# few enough that the work for them stays small, as each song added to a Playlist
# takes the server a few KB. The web app sends a bigger selection in parts.
MOST_AT_ONCE = 10_000
SongIds = Annotated[list[int], Field(max_length=MOST_AT_ONCE)]

SortKey = Literal[
    "title",
    "seconds",
    "artist",
    "album",
    "rating",
    "plays",
    "added_at",
    "imported_by",
    "imported_at",
    "track_number",
    "disc_number",
]
SORT_COLUMNS = {
    "title": func.lower(Track.title),
    "seconds": Track.seconds,
    "artist": func.lower(Track.artist),
    "album": func.lower(Track.album),
    "rating": func.coalesce(LibraryEntry.rating, 0),
    "plays": func.coalesce(LibraryEntry.plays, 0),
    "added_at": LibraryEntry.added_at,
    "imported_by": func.lower(Member.username),
    "imported_at": Track.imported_at,
    "track_number": Track.track_number,
    "disc_number": Track.disc_number,
}
# Whose Album a Track is on, as Import groups them: the album artist, else
# "Compilations" for a compilation, else the artist.
ALBUM_ARTIST_NAME = case(
    (Track.album_artist != "", Track.album_artist),
    (Track.compilation, COMPILATIONS),
    else_=Track.artist,
)
# The album artist part of the album key: lower-cased by Python at Import,
# so it also matches "Ø" and "ø", which SQLite's lower() would not.
ARTIST_KEY: ColumnElement[str] = func.substr(
    Track.album_key, func.instr(Track.album_key, "\x1f") + 1, type_=String
)
# The full-text index over Tracks (schema migration 0005), by Track id.
TRACK_SEARCH = table("track_search", column("rowid"))
# A song without a disc number is on disc 1, as in the Inbox and file names.
IN_ALBUM_ORDER = (
    func.coalesce(Track.disc_number, 1),
    Track.track_number,
    Track.id,
)
# With no sort chosen, and within equal values: Albums together, each in
# track order, as desktop music players list a library. Ordering by the album key keeps
# every song of an Album together, so the list can be shown Album by Album.
DEFAULT_ORDER = (ARTIST_KEY, Track.album_key, *IN_ALBUM_ORDER)


class Mark(StrEnum):
    """A Member's strong feeling about a Track, besides its rating."""

    LOVED = "loved"
    DISLIKED = "disliked"


class TrackRow(BaseModel):
    id: int
    title: str
    artist: str
    album: str
    album_key: str
    album_artist: str  # whose Album it is, or "Compilations"
    genre: str
    year: int | None
    disc_number: int | None
    track_number: int | None
    seconds: float
    has_artwork: bool
    imported_by: str | None  # None once the importing Member is removed
    imported_at: datetime
    in_library: bool
    rating: int
    mark: Mark | None
    plays: int
    last_played: datetime | None
    added_at: datetime | None  # to the Member's Library
    in_inbox: bool  # still in the Member's own Inbox, such as a song playing from it


class TrackPage(BaseModel):
    total: int
    total_albums: int
    # Of the whole list, for the status line.
    total_seconds: float
    tracks: list[TrackRow]


class Scope(BaseModel):
    """Which Tracks a list shows: the Member's Library or the whole
    Collection, optionally only one Album or one artist (by key), one genre
    (ignoring case), a range of years, the Member's loved songs, the songs
    not in their Library or those added to the Collection in the last days,
    and only those matching a search."""

    library_only: bool
    album: str | None = None
    artist: str | None = None
    genre: str | None = None
    from_year: int | None = None
    to_year: int | None = None
    loved_only: bool = False
    not_in_library: bool = False
    added_days: int | None = None
    search: str | None = None


def match_query(search: str) -> str | None:
    """An FTS5 query finding every word of the search as the start of a word
    in title, artist, album or album artist: "fleet mac" finds "Fleetwood
    Mac". Only letters and digits count, so nothing typed is FTS5 syntax."""
    words = re.findall(r"\w+", search)
    return " ".join(f'"{word}"*' for word in words) or None


def _with_entry(statement: Select, member: Member) -> Select:
    """Joined with the Member's Library entry for each Track, if any."""
    return statement.outerjoin(
        LibraryEntry,
        and_(LibraryEntry.track_id == Track.id, LibraryEntry.member_id == member.id),
    )


def _scoped(statement: Select, member: Member, scope: Scope) -> Select:
    statement = _with_entry(statement, member).where(Track.in_inbox.is_(False))
    if scope.library_only:
        statement = statement.where(LibraryEntry.track_id.is_not(None))
    if scope.not_in_library:
        statement = statement.where(LibraryEntry.track_id.is_(None))
    if scope.added_days is not None:
        since = utcnow() - timedelta(days=scope.added_days)
        statement = statement.where(Track.imported_at >= since)
    if scope.album is not None:
        statement = statement.where(Track.album_key == scope.album)
    if scope.artist is not None:
        statement = statement.where(ARTIST_KEY == scope.artist)  # noqa: SIM300
    if scope.genre is not None:
        statement = statement.where(Track.genre.collate("NOCASE") == scope.genre)
    if scope.loved_only:
        statement = statement.where(LibraryEntry.mark == Mark.LOVED.value)
    if scope.from_year is not None:
        statement = statement.where(Track.year >= scope.from_year)
    if scope.to_year is not None:
        statement = statement.where(Track.year <= scope.to_year)
    query = match_query(scope.search or "")
    if query:
        matching = select(TRACK_SEARCH.c.rowid).where(
            text("track_search MATCH :match").bindparams(match=query)
        )
        statement = statement.where(Track.id.in_(matching))
    return statement


def _order(sort: SortKey | None, descending: bool) -> list:
    if sort == "album":
        # An Album's songs stay in track order whichever way the Albums go.
        # The album key is the title, then the album artist.
        return [
            Track.album_key.desc() if descending else Track.album_key,
            *IN_ALBUM_ORDER,
        ]
    order = list(DEFAULT_ORDER)
    if sort:
        column = SORT_COLUMNS[sort]
        order.insert(0, column.desc() if descending else column)
    return order


def _rows(db: Session, statement: Select) -> list[TrackRow]:
    return [
        TrackRow(
            id=track.id,
            title=track.title,
            artist=track.artist,
            album=track.album,
            album_key=track.album_key,
            album_artist=track.album_artist
            or (COMPILATIONS if track.compilation else track.artist),
            genre=track.genre,
            year=track.year,
            disc_number=track.disc_number,
            track_number=track.track_number,
            seconds=track.seconds,
            has_artwork=track.has_artwork,
            imported_by=importer,
            imported_at=track.imported_at,
            in_library=entry is not None,
            rating=entry.rating if entry else 0,
            mark=Mark(entry.mark) if entry and entry.mark else None,
            plays=entry.plays if entry else 0,
            last_played=entry.last_played if entry else None,
            added_at=entry.added_at if entry else None,
            in_inbox=track.in_inbox,
        )
        for track, entry, importer in db.execute(statement).all()
    ]


def _member_data(member: Member) -> Select:
    """Tracks with the Member's Library entry and their importer's name."""
    return _with_entry(select(Track, LibraryEntry, Member.username), member).outerjoin(
        Member, Member.id == Track.imported_by_id
    )


def _with_member_data(member: Member, scope: Scope) -> Select:
    return _scoped(
        select(Track, LibraryEntry, Member.username), member, scope
    ).outerjoin(Member, Member.id == Track.imported_by_id)


def track_page(
    db: Session,
    member: Member,
    scope: Scope,
    *,
    sort: SortKey | None,
    descending: bool,
    offset: int,
    limit: int,
) -> TrackPage:
    total, total_albums, total_seconds = db.execute(
        _scoped(
            select(
                func.count(),
                func.count(func.distinct(Track.album_key)),
                func.coalesce(func.sum(Track.seconds), 0.0),
            ).select_from(Track),
            member,
            scope,
        )
    ).one()
    statement = _with_member_data(member, scope).order_by(*_order(sort, descending))
    return TrackPage(
        total=total,
        total_albums=total_albums,
        total_seconds=total_seconds,
        tracks=_rows(db, statement.offset(offset).limit(limit)),
    )


def track_ids(
    db: Session,
    member: Member,
    scope: Scope,
    *,
    sort: SortKey | None,
    descending: bool,
) -> list[int]:
    """Every Track id of the list in its order, for the player's queue. Ids
    are small, so even a 30,000-song Collection is one short answer."""
    statement = _scoped(select(Track.id), member, scope)
    if sort == "imported_by":  # the only order that needs the importer
        statement = statement.outerjoin(Member, Member.id == Track.imported_by_id)
    return list(db.scalars(statement.order_by(*_order(sort, descending))))


def tracks_by_id(
    db: Session, member: Member, ids: list[int], *, own_inbox: bool = False
) -> list[TrackRow]:
    """The Collection Tracks among the ids, in the order asked; with
    `own_inbox`, also those in the Member's own Inbox, such as songs playing
    from it."""
    shown = Track.in_inbox.is_(False)
    if own_inbox:
        shown = or_(shown, Track.imported_by_id == member.id)
    statement = _member_data(member).where(Track.id.in_(ids), shown)
    found = {row.id: row for row in _rows(db, statement)}
    return [found[i] for i in ids if i in found]


def random_tracks(
    db: Session, member: Member, scope: Scope, *, count: int
) -> list[TrackRow]:
    """Up to `count` Tracks of the scope, picked at random."""
    statement = _with_member_data(member, scope).order_by(func.random())
    return _rows(db, statement.limit(count))


class TrackIds(BaseModel):
    ids: list[int]


class Tracks(BaseModel):
    tracks: list[TrackRow]


class AlbumRow(BaseModel):
    key: str
    title: str
    artist: str  # the album artist, or "Compilations"
    artist_key: str
    compilation: bool
    year: int | None
    songs: int  # in the list's scope: in my Library, or in the Collection
    seconds: float
    in_library: int  # how many of those songs are in my Library
    artwork_track_id: int | None  # a song whose artwork is the cover
    imported_at: datetime  # when its first song came into the Collection
    plays: int  # the Member's plays of its songs
    last_played: datetime | None  # the last time the Member played one


class AlbumPage(BaseModel):
    total: int
    albums: list[AlbumRow]


# An Album's statistics for the Member, over its songs in their Library.
ALBUM_PLAYS = func.coalesce(func.sum(LibraryEntry.plays), 0)
ALBUM_LAST_PLAYED = func.max(LibraryEntry.last_played)
ALBUM_RATING = func.avg(case((LibraryEntry.rating > 0, LibraryEntry.rating)))
ALBUM_LOVED = func.count(case((LibraryEntry.mark == Mark.LOVED.value, 1)))
ALBUM_YEAR = func.max(Track.year)
BY_ARTIST = (func.min(ARTIST_KEY), Track.album_key)

AlbumOrder = Literal[
    "artist",
    "title",
    "newest",
    "frequent",
    "recent",
    "highest",
    "loved",
    "random",
    "year",
    "year_descending",
]
# How each order sorts Albums, and which Albums it leaves out, if any: the
# most played only lists Albums played at all, and so on.
ALBUM_ORDERS: dict[str, tuple[tuple, ColumnElement[bool] | None]] = {
    "artist": (BY_ARTIST, None),
    "title": ((Track.album_key,), None),
    "newest": ((func.min(Track.imported_at).desc(), *BY_ARTIST), None),
    "frequent": ((ALBUM_PLAYS.desc(), *BY_ARTIST), ALBUM_PLAYS > 0),
    "recent": ((ALBUM_LAST_PLAYED.desc(), *BY_ARTIST), ALBUM_LAST_PLAYED.is_not(None)),
    "highest": ((ALBUM_RATING.desc(), *BY_ARTIST), ALBUM_RATING.is_not(None)),
    "loved": (BY_ARTIST, ALBUM_LOVED > 0),
    "random": ((func.random(),), None),
    "year": ((ALBUM_YEAR, *BY_ARTIST), None),
    "year_descending": ((ALBUM_YEAR.desc(), *BY_ARTIST), None),
}


def album_page(
    db: Session,
    member: Member,
    scope: Scope,
    *,
    offset: int,
    limit: int,
    order: AlbumOrder = "artist",
) -> AlbumPage:
    """Albums in the scope, by album artist and then title as desktop
    music players show them, or in another order. Titles and names come from one of the
    Album's Tracks."""
    order_by, having = ALBUM_ORDERS[order]
    albums = _scoped(
        select(
            Track.album_key.label("key"),
            func.min(Track.album).label("title"),
            func.min(ALBUM_ARTIST_NAME).label("artist"),
            func.min(ARTIST_KEY).label("artist_key"),
            func.max(Track.compilation).label("compilation"),
            ALBUM_YEAR.label("year"),
            func.count().label("songs"),
            func.coalesce(func.sum(Track.seconds), 0.0).label("seconds"),
            func.count(LibraryEntry.track_id).label("in_library"),
            func.min(case((Track.has_artwork, Track.id))).label("artwork_track_id"),
            func.min(Track.imported_at).label("imported_at"),
            ALBUM_PLAYS.label("plays"),
            ALBUM_LAST_PLAYED.label("last_played"),
        ).select_from(Track),
        member,
        scope,
    ).group_by(Track.album_key)
    if having is not None:
        albums = albums.having(having)
    total = db.scalar(select(func.count()).select_from(albums.subquery()))
    rows = db.execute(albums.order_by(*order_by).offset(offset).limit(limit)).all()
    return AlbumPage(
        total=total or 0, albums=[AlbumRow(**row._asdict()) for row in rows]
    )


class GenreRow(BaseModel):
    name: str
    songs: int
    albums: int


def genres(db: Session, member: Member, scope: Scope) -> list[GenreRow]:
    """The genres of the Tracks in the scope, alphabetically, ignoring case."""
    rows = db.execute(
        _scoped(
            select(
                func.min(Track.genre),
                func.count(),
                func.count(func.distinct(Track.album_key)),
            ).select_from(Track),
            member,
            scope,
        )
        .where(Track.genre != "")
        .group_by(Track.genre.collate("NOCASE"))
        .order_by(Track.genre.collate("NOCASE"))
    ).all()
    return [
        GenreRow(name=name, songs=songs, albums=albums) for name, songs, albums in rows
    ]


class ArtistRow(BaseModel):
    key: str
    name: str
    albums: int
    songs: int
    seconds: float
    in_library: int  # how many of the songs are in my Library


class ArtistPage(BaseModel):
    total: int
    artists: list[ArtistRow]


def artist_page(
    db: Session, member: Member, scope: Scope, *, offset: int, limit: int
) -> ArtistPage:
    """Album artists in the scope, alphabetically, with "Compilations" as one
    of them, as in desktop music players."""
    total = db.scalar(
        _scoped(
            select(func.count(func.distinct(ARTIST_KEY))).select_from(Track),
            member,
            scope,
        )
    )
    rows = db.execute(
        _scoped(
            select(
                ARTIST_KEY,
                func.min(ALBUM_ARTIST_NAME),
                func.count(func.distinct(Track.album_key)),
                func.count(),
                func.coalesce(func.sum(Track.seconds), 0.0),
                func.count(LibraryEntry.track_id),
            ).select_from(Track),
            member,
            scope,
        )
        .group_by(ARTIST_KEY)
        .order_by(ARTIST_KEY)
        .offset(offset)
        .limit(limit)
    ).all()
    return ArtistPage(
        total=total or 0,
        artists=[
            ArtistRow(
                key=key,
                name=name,
                albums=albums,
                songs=songs,
                seconds=seconds,
                in_library=in_library,
            )
            for key, name, albums, songs, seconds, in_library in rows
        ],
    )
