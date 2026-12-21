"""Discover, a prototype: Creative Commons music to bring into the Inbox. The
browser sees the source only through this server."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel

from songelier.api.auth import current_member
from songelier.errors import NotFound
from songelier.music.discover import Licence, Source

router = APIRouter(prefix="/api/discover", dependencies=[Depends(current_member)])


def get_source(request: Request) -> Source:
    return request.app.state.discover


SourceDep = Annotated[Source, Depends(get_source)]


class AlbumOut(BaseModel):
    id: str
    title: str
    artist: str
    year: int
    genre: str
    licence: Licence
    source: str
    songs: int
    seconds: int


class AlbumsOut(BaseModel):
    genres: list[str]
    albums: list[AlbumOut]


@router.get("/albums")
def albums(
    source: SourceDep,
    search: Annotated[str, Query(max_length=200)] = "",
    genre: Annotated[str | None, Query(max_length=100)] = None,
    fully_free: bool = False,
) -> AlbumsOut:
    """Albums to discover, and the genres to narrow them down by."""
    found = source.search(search, genre or None, fully_free)
    return AlbumsOut(
        genres=source.genres(),
        albums=[
            AlbumOut.model_validate(album, from_attributes=True) for album in found
        ],
    )


@router.get("/albums/{album_id}/cover")
def cover(album_id: str, source: SourceDep) -> Response:
    picture = source.cover(album_id)
    if picture is None:
        raise NotFound("That Album is gone.")
    return Response(picture.data, media_type=picture.mime)
