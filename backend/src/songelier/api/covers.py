"""Finding a cover online for an Album. The browser sees them through this server
(ADR-0006)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, StringConstraints

from songelier.api.auth import current_member
from songelier.errors import NotFound, Refused
from songelier.music.covers import COVER_SEARCH_OFF, CoverFinder, Unavailable

router = APIRouter(prefix="/api/covers", dependencies=[Depends(current_member)])


def get_finder(request: Request) -> CoverFinder:
    """The finder, unless the settings turn cover search off."""
    finder: CoverFinder | None = request.app.state.covers
    if finder is None:
        raise Refused(COVER_SEARCH_OFF)
    return finder


Finder = Annotated[CoverFinder, Depends(get_finder)]
Term = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class SearchIn(BaseModel):
    artist: Term | None = None
    album: Annotated[Term, StringConstraints(min_length=1)]


class CoverOut(BaseModel):
    id: str
    width: int
    height: int


class SearchOut(BaseModel):
    covers: list[CoverOut]


@router.post("/search")
def search(body: SearchIn, finder: Finder) -> SearchOut:
    """Look an Album up by album artist (or artist) and album, or the album
    alone for a Compilation, and offer the covers found."""
    try:
        covers = finder.search(body.artist or None, body.album)
    except Unavailable as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Can't reach MusicBrainz right now. Try again later, or choose a picture.",
        ) from error
    return SearchOut(
        covers=[CoverOut(id=c.id, width=c.width, height=c.height) for c in covers]
    )


@router.get("/{cover_id}")
def preview(cover_id: str, finder: Finder) -> Response:
    """A cover found by a search, at the size it would be saved."""
    cover = finder.cover(cover_id)
    if cover is None:
        raise NotFound("That cover is gone.")
    return Response(cover.data, media_type=cover.mime)
