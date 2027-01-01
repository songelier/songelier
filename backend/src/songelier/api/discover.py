"""Discover: music to find, preview and download into the Inbox (ADR-0013).
The browser sees the sources only through this server."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from songelier.api.auth import CurrentMember, current_member
from songelier.deps import Db, WorkerDep
from songelier.errors import NotFound, Refused
from songelier.jobs import JobOut, job_out
from songelier.music.discover import Discover, FoundAlbum, Licence, Search
from songelier.music.discover.downloads import start_download

router = APIRouter(prefix="/api/discover", dependencies=[Depends(current_member)])

# Covers and songs at a source don't change; the browser may keep them a day.
KEEP = "private, max-age=86400"


def get_discover(request: Request) -> Discover:
    """The sources, unless there are none."""
    discover: Discover = request.app.state.discover
    if not discover.on:
        raise Refused("Discover isn't set up on this server.")
    return discover


DiscoverDep = Annotated[Discover, Depends(get_discover)]


class LicenceOut(BaseModel):
    name: str
    url: str
    fully_free: bool


def licence_out(licence: Licence) -> LicenceOut:
    return LicenceOut(name=licence.name, url=licence.url, fully_free=licence.fully_free)


class SongOut(BaseModel):
    id: str
    title: str
    number: int  # on its disc
    disc: int
    seconds: int
    licence: LicenceOut | None
    playable: bool
    downloadable: bool


class AlbumOut(BaseModel):
    source: str
    source_name: str
    id: str
    title: str
    artist: str
    year: int | None
    genre: str
    licences: list[LicenceOut]
    downloadable: bool
    page: str
    songs: list[SongOut]


def album_out(discover: Discover, album: FoundAlbum) -> AlbumOut:
    return AlbumOut(
        source=album.source,
        source_name=discover.source(album.source).name,
        id=album.id,
        title=album.title,
        artist=album.artist,
        year=album.year,
        genre=album.genre,
        licences=[licence_out(licence) for licence in album.licences],
        downloadable=album.downloadable,
        page=album.page,
        songs=[
            SongOut(
                id=song.id,
                title=song.title,
                number=song.number,
                disc=song.disc,
                seconds=song.seconds,
                licence=licence_out(song.licence) if song.licence else None,
                playable=song.playable,
                downloadable=song.downloadable,
            )
            for song in album.songs
        ],
    )


class SourceOut(BaseModel):
    name: str  # such as "Jamendo"
    licensed: bool  # its songs come under licences, such as Creative Commons


class AlbumsOut(BaseModel):
    sources: list[SourceOut]
    genres: list[str]
    albums: list[AlbumOut]
    # Sources that couldn't be reached, by name.
    unavailable: list[str]


@router.get("/albums")
def albums(
    discover: DiscoverDep,
    search: Annotated[str, Query(max_length=200)] = "",
    genre: Annotated[str | None, Query(max_length=100)] = None,
    fully_free: bool = False,
) -> AlbumsOut:
    """Albums found in every source, and the genres to narrow them down by.
    Without a search, what's popular."""
    found = discover.search(Search(search.strip(), genre or None, fully_free))
    return AlbumsOut(
        sources=[
            SourceOut(name=source.name, licensed=source.licensed)
            for source in discover.sources
        ],
        genres=discover.genres(),
        albums=[album_out(discover, album) for album in found.albums],
        unavailable=found.unavailable,
    )


@router.get("/{source}/albums/{album_id}")
def album(source: str, album_id: str, discover: DiscoverDep) -> AlbumOut:
    found = discover.source(source).album(album_id)
    if found is None:
        raise NotFound("That Album is gone.")
    return album_out(discover, found)


@router.get("/{source}/albums/{album_id}/cover")
def cover(source: str, album_id: str, discover: DiscoverDep) -> Response:
    picture = discover.source(source).cover(album_id)
    if picture is None:
        raise NotFound("That Album has no cover.")
    return Response(
        picture.data, media_type=picture.mime, headers={"Cache-Control": KEEP}
    )


@router.get("/{source}/songs/{song_id}/stream")
def stream(
    source: str,
    song_id: str,
    discover: DiscoverDep,
    range: Annotated[str | None, Header(max_length=100)] = None,
) -> StreamingResponse:
    """A song's audio, passed on from the source as it comes, to preview it."""
    audio = discover.source(source).stream(song_id, range)
    headers = {"Accept-Ranges": "bytes", "Cache-Control": KEEP}
    if audio.length is not None:
        headers["Content-Length"] = str(audio.length)
    if audio.content_range:
        headers["Content-Range"] = audio.content_range
    return StreamingResponse(
        audio.chunks, audio.status, headers=headers, media_type=audio.media_type
    )


@router.post(
    "/{source}/albums/{album_id}/download", status_code=status.HTTP_202_ACCEPTED
)
def download(
    source: str,
    album_id: str,
    member: CurrentMember,
    db: Db,
    worker: WorkerDep,
    discover: DiscoverDep,
) -> JobOut:
    """Start downloading the songs of an Album that may be downloaded into
    the Member's Inbox."""
    return job_out(start_download(db, worker, discover, member, source, album_id))


@router.post(
    "/{source}/albums/{album_id}/songs/{song_id}/download",
    status_code=status.HTTP_202_ACCEPTED,
)
def download_song(
    source: str,
    album_id: str,
    song_id: str,
    member: CurrentMember,
    db: Db,
    worker: WorkerDep,
    discover: DiscoverDep,
) -> JobOut:
    """Start downloading one song of an Album into the Member's Inbox, tagged as
    part of that Album."""
    job = start_download(db, worker, discover, member, source, album_id, song_id)
    return job_out(job)
