"""The browsing routes My Library and the Collection share: songs (all of
them, or one Album or artist), every song id for the player, Albums and
artists, each narrowed by a search (`q`) if given, and in the Collection to
the songs not in my Library or added lately, if asked."""

from typing import Annotated

from fastapi import APIRouter, Query

from songelier.api.auth import CurrentMember
from songelier.deps import Db
from songelier.music.track_lists import (
    AlbumPage,
    ArtistPage,
    Scope,
    SortKey,
    TrackIds,
    TrackPage,
    album_page,
    artist_page,
    track_ids,
    track_page,
)

Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=500)]
AlbumKey = Annotated[str | None, Query(description="An Album's key")]
ArtistKey = Annotated[str | None, Query(description="An artist's key")]
Search = Annotated[
    str | None,
    Query(max_length=200, description="Words to find in title, artist or album"),
]
NotInLibrary = Annotated[
    bool, Query(description="Only songs that aren't in my Library")
]
AddedDays = Annotated[
    int | None,
    Query(
        ge=1, le=36500, description="Only songs added to the Collection in these days"
    ),
]


def add_browse_routes(router: APIRouter, *, library_only: bool) -> None:
    """Add the browsing routes to My Library's or the Collection's router."""

    def scope(
        album: str | None,
        artist: str | None,
        q: str | None,
        not_in_library: bool,
        added_days: int | None,
    ) -> Scope:
        return Scope(
            library_only=library_only,
            album=album,
            artist=artist,
            search=q,
            not_in_library=not_in_library,
            added_days=added_days,
        )

    @router.get("")
    def list_songs(
        member: CurrentMember,
        db: Db,
        sort: SortKey | None = None,
        descending: bool = False,
        album: AlbumKey = None,
        artist: ArtistKey = None,
        q: Search = None,
        not_in_library: NotInLibrary = False,
        added_days: AddedDays = None,
        offset: Offset = 0,
        limit: Limit = 200,
    ) -> TrackPage:
        """A page of songs, sorted by any column, optionally of one Album or
        artist, with whether each is in my Library."""
        return track_page(
            db,
            member,
            scope(album, artist, q, not_in_library, added_days),
            sort=sort,
            descending=descending,
            offset=offset,
            limit=limit,
        )

    @router.get("/ids")
    def list_ids(
        member: CurrentMember,
        db: Db,
        sort: SortKey | None = None,
        descending: bool = False,
        album: AlbumKey = None,
        artist: ArtistKey = None,
        q: Search = None,
        not_in_library: NotInLibrary = False,
        added_days: AddedDays = None,
    ) -> TrackIds:
        """Every song id in the list's order, so the player can queue all of
        it and whole Albums can be added or removed."""
        return TrackIds(
            ids=track_ids(
                db,
                member,
                scope(album, artist, q, not_in_library, added_days),
                sort=sort,
                descending=descending,
            )
        )

    @router.get("/albums")
    def list_albums(
        member: CurrentMember,
        db: Db,
        album: AlbumKey = None,
        artist: ArtistKey = None,
        q: Search = None,
        not_in_library: NotInLibrary = False,
        added_days: AddedDays = None,
        offset: Offset = 0,
        limit: Limit = 200,
    ) -> AlbumPage:
        """A page of Albums, optionally one Album or one artist's."""
        return album_page(
            db,
            member,
            scope(album, artist, q, not_in_library, added_days),
            offset=offset,
            limit=limit,
        )

    @router.get("/artists")
    def list_artists(
        member: CurrentMember,
        db: Db,
        artist: ArtistKey = None,
        q: Search = None,
        not_in_library: NotInLibrary = False,
        added_days: AddedDays = None,
        offset: Offset = 0,
        limit: Limit = 200,
    ) -> ArtistPage:
        """A page of album artists, optionally just one."""
        return artist_page(
            db,
            member,
            scope(None, artist, q, not_in_library, added_days),
            offset=offset,
            limit=limit,
        )
