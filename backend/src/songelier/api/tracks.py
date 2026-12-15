"""Single Tracks of the Collection, or of the Member's own Inbox: looking them
up and streaming their audio."""

import logging
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response

from songelier.api.auth import CurrentMember, current_member
from songelier.deps import Db, StorageDep
from songelier.errors import NotFound
from songelier.music.track_lists import Tracks, tracks_by_id
from songelier.music.tracks import collection_tracks
from songelier.responses import artwork_response, audio_response
from songelier.storage.ffmpeg import TranscodeBusy, TranscodeError
from songelier.storage.models import Track

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tracks", dependencies=[Depends(current_member)])


@router.get("")
def look_up(
    member: CurrentMember,
    db: Db,
    ids: Annotated[list[int], Query(max_length=500)],
) -> Tracks:
    """Tracks by id, in the order asked, e.g. the songs coming up in the
    player's queue. Ids neither in the Collection nor in the Member's own
    Inbox are left out."""
    return Tracks(tracks=tracks_by_id(db, member, ids, own_inbox=True))


def _playable(
    db: Db, storage: StorageDep, member: CurrentMember, track_id: int
) -> tuple[Track, Path]:
    """A Track of the Collection, or of the Member's own Inbox, and its file."""
    track = db.get(Track, track_id)
    if track is not None and track.in_inbox and track.imported_by_id == member.id:
        return track, storage.inbox_file(track.path)
    (track,) = collection_tracks(db, [track_id])
    return track, storage.music_file(track.path)


@router.get("/{track_id}/stream")
def stream(
    track_id: int, member: CurrentMember, db: Db, storage: StorageDep
) -> FileResponse:
    """The audio of any Track in the Collection, or in the Member's own Inbox:
    the original file, or for Apple Lossless a cached FLAC version, since only
    Safari plays ALAC."""
    track, path = _playable(db, storage, member, track_id)
    if track.codec == "alac":
        try:
            path = storage.transcode_cache.flac_version(track.id, path)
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
    return audio_response(path)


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
    _, path = _playable(db, storage, member, track_id)
    answer = artwork_response(request, path, size)
    if answer is None:
        raise NotFound("No artwork.")
    return answer
