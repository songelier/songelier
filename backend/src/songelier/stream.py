"""Single Tracks of the Collection: looking them up and streaming their audio."""

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, Db, current_member
from songelier.ffmpeg import TranscodeBusy, TranscodeError
from songelier.inbox import StorageDep
from songelier.models import Track
from songelier.storage import read_artwork
from songelier.track_lists import Tracks, tracks_by_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tracks", dependencies=[Depends(current_member)])

# By file name, because the browser needs the container type.
AUDIO_TYPES = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/ogg",
}


@router.get("")
def look_up(
    member: CurrentMember,
    db: Db,
    ids: Annotated[list[int], Query(max_length=500)],
) -> Tracks:
    """Tracks by id, in the order asked, e.g. the songs coming up in the
    player's queue. Ids not in the Collection are left out."""
    return Tracks(tracks=tracks_by_id(db, member, ids))


def collection_track(db: Session, track_id: int) -> Track | None:
    """A Track of the Collection; None for an unknown id or an Inbox Track."""
    track = db.get(Track, track_id)
    return None if track is None or track.in_inbox else track


def _collection_track(db: Db, track_id: int) -> Track:
    track = collection_track(db, track_id)
    if track is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not in the Collection.")
    return track


def audio_response(path: Path) -> FileResponse:
    """An audio file, with its type. Starlette answers Range requests with
    206 Partial Content, so players can seek."""
    return FileResponse(
        path,
        media_type=AUDIO_TYPES.get(path.suffix.lower(), "application/octet-stream"),
    )


@router.get("/{track_id}/stream")
def stream(track_id: int, db: Db, storage: StorageDep) -> FileResponse:
    """The audio of any Track in the Collection: the original file, or for
    Apple Lossless a cached FLAC version, since only Safari plays ALAC."""
    track = _collection_track(db, track_id)
    if track.codec == "alac":
        try:
            path = storage.flac_version(track.id, track.path)
        except TranscodeBusy as error:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "The server is busy converting songs. Try again in a moment.",
                headers={"Retry-After": "5"},
            ) from error
        except TranscodeError as error:
            logger.warning("Converting Track %s failed: %s", track.id, error)
            raise HTTPException(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                "Couldn't convert this song for playing.",
            ) from error
    else:
        path = storage.music_file(track.path)
    return audio_response(path)


@router.get("/{track_id}/artwork")
def artwork(
    track_id: int, request: Request, member: CurrentMember, db: Db, storage: StorageDep
) -> Response:
    """The picture embedded in the Track's file: one in the Collection, or in
    the Member's own Inbox. Browsers keep it but check back each time; the
    answer comes from the file's size and time, without reading it, and a
    new cover (or any rewrite of the file) shows at once."""
    track = db.get(Track, track_id)
    if track is not None and track.in_inbox and track.imported_by_id == member.id:
        path = storage.inbox_file(track.path)
    else:
        path = storage.music_file(_collection_track(db, track_id).path)
    info = path.stat()
    headers = {
        "Cache-Control": "private, no-cache",
        "ETag": f'"{info.st_mtime_ns:x}-{info.st_size:x}"',
    }
    if request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    found = read_artwork(path)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No artwork.")
    data, media_type = found
    return Response(data, media_type=media_type, headers=headers)
