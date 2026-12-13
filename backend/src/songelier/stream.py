"""Single Tracks of the Collection: looking them up and streaming their audio."""

import io
import logging
import threading
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response
from PIL import Image

from songelier.audio_files import read_artwork
from songelier.auth import CurrentMember, current_member
from songelier.deps import Db, StorageDep
from songelier.ffmpeg import TranscodeBusy, TranscodeError
from songelier.models import Track
from songelier.track_lists import Tracks, tracks_by_id
from songelier.tracks import collection_tracks

logger = logging.getLogger(__name__)

# A page of Albums asks for many covers at once, and a large one takes tens of
# megabytes of memory while it is shrunk.
_shrinking = threading.Semaphore(4)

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
    (track,) = collection_tracks(db, [track_id])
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


def artwork_response(
    request: Request, path: Path, fit: int | None = None
) -> Response | None:
    """The picture embedded in an audio file, fitted within a size if asked;
    None when it has none. Whoever asked keeps it but checks back each time.
    The answer to that comes from the file's size and time, without reading
    it, and a new cover (or any rewrite of the file) shows at once."""
    info = path.stat()
    headers = {
        "Cache-Control": "private, no-cache",
        "ETag": f'"{info.st_mtime_ns:x}-{info.st_size:x}-{fit or ""}"',
    }
    if request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    found = read_artwork(path)
    if found is None:
        return None
    data, media_type = _resized(*found, fit) if fit else found
    return Response(data, media_type=media_type, headers=headers)


def _resized(data: bytes, media_type: str, size: int) -> tuple[bytes, str]:
    """The picture fitted within size x size, never made larger. It becomes a
    JPEG, many times smaller than a PNG of a photo, unless parts of it are
    see-through. A picture Pillow can't read is left as it is."""
    try:
        with _shrinking, Image.open(io.BytesIO(data)) as image:
            if max(image.size) <= size:
                return data, media_type
            png = image.has_transparency_data
            # The colours stay right only with the profile they were made for.
            profile = image.info.get("icc_profile") if image.mode != "CMYK" else None
            if image.mode == "P":  # few colours shrink badly
                image = image.convert("RGBA" if png else "RGB")
            image.thumbnail((size, size))
            if not png and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            out = io.BytesIO()
            kind = "PNG" if png else "JPEG"
            image.save(out, kind, quality=85, icc_profile=profile)
    except OSError, SyntaxError, ValueError, Image.DecompressionBombError:
        return data, media_type
    return out.getvalue(), "image/png" if png else "image/jpeg"


@router.get("/{track_id}/artwork")
def artwork(
    track_id: int,
    request: Request,
    member: CurrentMember,
    db: Db,
    storage: StorageDep,
    size: Annotated[int | None, Query(ge=1)] = None,
) -> Response:
    """The picture embedded in the Track's file: one in the Collection, or in
    the Member's own Inbox. With a size, fitted within that many pixels."""
    track = db.get(Track, track_id)
    if track is not None and track.in_inbox and track.imported_by_id == member.id:
        path = storage.inbox_file(track.path)
    else:
        (track,) = collection_tracks(db, [track_id])
        path = storage.music_file(track.path)
    answer = artwork_response(request, path, size)
    if answer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No artwork.")
    return answer
