"""Cover art and audio over OpenSubsonic (ADR-0007)."""

import logging
from pathlib import Path
from typing import Any

from fastapi import Response

from songelier.deps import get_storage
from songelier.music.track_lists import album_page
from songelier.music.tracks import collection_track
from songelier.responses import artwork_response, audio_response
from songelier.storage.ffmpeg import TranscodeBusy, TranscodeError
from songelier.storage.models import Track
from songelier.storage.transcode_cache import CONVERSIONS
from songelier.subsonic.entries import keyed_id, list_scope, track_number
from songelier.subsonic.protocol import (
    GENERIC,
    NOT_FOUND,
    Call,
    SubsonicError,
    method,
    whole_number,
)

logger = logging.getLogger(__name__)


def _cover_track(call: Call, value: str) -> Track | None:
    """The Track whose artwork a cover art id shows: a song's own, or an
    Album's first song with artwork."""
    number = track_number(value)
    keyed = keyed_id(value, "al")
    if keyed:
        folder, key = keyed
        scope = list_scope(folder, album=key)
        albums = album_page(call.db, call.me, scope, offset=0, limit=1).albums
        number = albums[0].artwork_track_id if albums else None
    track = collection_track(call.db, number) if number else None
    return track if track and track.has_artwork else None


@method("getCoverArt")
def get_cover_art(call: Call) -> dict[str, Any] | Response:
    """A song's or an Album's embedded artwork, at the size asked for, if
    smaller. Phone apps keep it and check back, as browsers do."""
    track = _cover_track(call, call.require("id"))
    if track is not None:
        path = get_storage(call.request).music_file(track.path)
        size = whole_number(call.params.get("size", ""))
        if answer := artwork_response(call.request, path, size):
            return answer
    raise SubsonicError(NOT_FOUND, "There's no cover art for this.")


def _song_file(call: Call) -> tuple[Track, Path]:
    number = track_number(call.require("id"))
    track = collection_track(call.db, number) if number else None
    if track is None:
        raise SubsonicError(NOT_FOUND, "There's no such song.")
    return track, get_storage(call.request).music_file(track.path)


# The bitrates smaller copies are made at, in kbps. A request is rounded down
# to one, so the cache holds a few sizes rather than every number asked for.
BITRATES = (32, 48, 64, 96, 128, 160, 192, 256, 320)
# For a song asked for in another format, without a bitrate.
OTHER_FORMAT_KBPS = 192


def _smaller(call: Call, track: Track, path: Path) -> tuple[str, int] | None:
    """The format and bitrate to convert a song to, or None for the original.
    A copy is made when the phone asks for less than the original's bitrate
    (`maxBitRate`, in kbps) or for another format (`format`); in MP3 unless
    another format is asked for, as Subsonic servers do. `format=raw` always
    means the original."""
    asked = call.params.get("format", "").lower()
    if asked == "raw":
        return None
    asked = "aac" if asked == "m4a" else asked
    format = asked if asked in CONVERSIONS else ""
    most = whole_number(call.params.get("maxBitRate", "")) or 0
    original = path.stat().st_size * 8 / 1000 / max(track.seconds, 1)
    smaller = 0 < most < original
    other = format not in ("", track.codec)
    if not smaller and not other:
        return None
    kbps = most if smaller else min(OTHER_FORMAT_KBPS, original)
    return format or "mp3", max([b for b in BITRATES if b <= kbps], default=32)


@method("stream")
def stream(call: Call) -> dict[str, Any] | Response:
    """A song's original file, with Range support, through the web player's
    code; or a smaller copy, for a phone on mobile data (see `_smaller`),
    converted on first play and kept in the transcode cache. Apple Lossless
    is sent as it is: iPhones play it, and the FLAC version exists only for
    browsers."""
    track, path = _song_file(call)
    smaller = _smaller(call, track, path)
    if smaller is not None:
        cache = get_storage(call.request).transcode_cache
        try:
            path = cache.smaller_version(track.id, path, track.codec, *smaller)
        except TranscodeBusy as error:
            raise SubsonicError(
                GENERIC, "The server is busy converting songs. Try again in a moment."
            ) from error
        except TranscodeError as error:
            logger.warning("Converting Track %s failed: %s", track.id, error)
            raise SubsonicError(GENERIC, "Couldn't convert this song.") from error
    return audio_response(path)


@method("download")
def download(call: Call) -> dict[str, Any] | Response:
    """A song's original file, for listening offline: never a smaller copy."""
    return audio_response(_song_file(call)[1])
