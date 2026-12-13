"""What a Member does in a phone app that counts as their own data, exactly as
in the web app: star ratings, loved songs ("starred" in the protocol) and
plays (ADR-0007).

It goes through the web app's own functions (`music/library.py`). Rating or loving
a song from the Collection adds it to the Member's Library, as adding it to a
Playlist does; plays only count for songs in the Library, as in the web app.
Albums and artists can't be loved, so starring one is refused.
"""

from datetime import UTC, datetime
from typing import Any

from songelier.music.library import own_entry, record_play
from songelier.music.track_lists import Mark, track_page
from songelier.storage.models import LibraryEntry, utcnow
from songelier.subsonic.entries import (
    EVERYTHING,
    list_scope,
    music_folder,
    song_entries,
    track_number,
)
from songelier.subsonic.protocol import (
    GENERIC,
    NOT_FOUND,
    Call,
    SubsonicError,
    method,
    whole_number,
)

ONLY_SONGS = "Only songs can be rated or loved, not albums or artists."


def _song_number(value: str) -> int:
    number = track_number(value)
    if number is not None:
        return number
    if value.startswith(("al-", "ar-")):
        raise SubsonicError(GENERIC, ONLY_SONGS)
    raise SubsonicError(NOT_FOUND, "There's no such song.")


def _entry(call: Call, value: str) -> LibraryEntry:
    """The Member's Library entry for a song, adding a Collection song to
    their Library first."""
    entry = own_entry(call.db, call.me, _song_number(value), add=True)
    if entry is None:
        raise SubsonicError(NOT_FOUND, "There's no such song.")
    return entry


def _starred_songs(call: Call) -> list[str]:
    if call.every("albumId") or call.every("artistId"):
        raise SubsonicError(GENERIC, ONLY_SONGS)
    return call.every("id") or [call.require("id")]


@method("setRating")
def set_rating(call: Call) -> dict[str, Any]:
    """Rate a song 1 to 5, or clear its rating with 0."""
    value = call.require("id")
    rating = call.require("rating")
    if rating not in ("0", "1", "2", "3", "4", "5"):
        raise SubsonicError(GENERIC, "A rating is from 0 to 5.")
    if rating == "0":
        entry = own_entry(call.db, call.me, _song_number(value))
    else:
        entry = _entry(call, value)
    if entry is not None:
        entry.rating = int(rating)
        call.db.commit()
    return {}


@method("star")
def star(call: Call) -> dict[str, Any]:
    """Love songs (one or more `id`s)."""
    for value in _starred_songs(call):
        _entry(call, value).mark = Mark.LOVED.value
    call.db.commit()
    return {}


@method("unstar")
def unstar(call: Call) -> dict[str, Any]:
    """Stop loving songs. A song that isn't loved is left as it is."""
    for value in _starred_songs(call):
        entry = own_entry(call.db, call.me, _song_number(value))
        if entry is not None and entry.mark == Mark.LOVED.value:
            entry.mark = None
    call.db.commit()
    return {}


@method("scrobble")
def scrobble(call: Call) -> dict[str, Any]:
    """Count plays to the end (`submission=true`, the default), each at the
    `time` the phone app sends, in milliseconds: earlier for plays made
    offline. "Now playing" (`submission=false`) is accepted and ignored, and
    so are songs not in the Member's Library, as in the web app."""
    songs = call.every("id") or [call.require("id")]
    if call.params.get("submission", "true").lower() == "false":
        return {}
    times = call.every("time")
    now = utcnow()
    for place, value in enumerate(songs):
        at = now
        sent = whole_number(times[place]) if place < len(times) else None
        if sent is not None and sent < now.replace(tzinfo=UTC).timestamp() * 1000:
            at = datetime.fromtimestamp(sent / 1000, UTC).replace(tzinfo=None)
        record_play(call.db, call.me, _song_number(value), at)
    call.db.commit()
    return {}


def _loved(call: Call) -> dict[str, Any]:
    folder = music_folder(call)
    page = track_page(
        call.db,
        call.me,
        list_scope(folder, loved_only=True),
        sort=None,
        descending=False,
        offset=0,
        limit=EVERYTHING,
    )
    return {"song": song_entries(call, folder, page.tracks)}


@method("getStarred2")
def get_starred2(call: Call) -> dict[str, Any]:
    """The Member's loved songs. Albums and artists can't be loved."""
    return {"starred2": _loved(call)}


@method("getStarred")
def get_starred(call: Call) -> dict[str, Any]:
    return {"starred": _loved(call)}
