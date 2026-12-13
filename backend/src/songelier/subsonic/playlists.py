"""A Member's Playlists in a phone app: listing, playing, making and changing
them (ADR-0007).

The changes go through the web app's own Playlist functions (`music/playlists.py`),
so they show at once in either. Only the Member's own Playlists are reachable.
Songs added land in the Member's Library, and a song a Playlist already holds
is simply added again (ADR-0001): the protocol has no way to ask, as the web
app does. Playlist ids are `pl-<id>`.
"""

from typing import Any

from songelier.music.playlists import (
    LONGEST_NAME,
    add_songs_to,
    new_playlist,
    own_playlist,
    own_playlists,
    playlist_entries,
    playlist_songs,
    remove_entries_from,
    rename,
)
from songelier.people.members import is_called
from songelier.storage.models import Playlist
from songelier.subsonic.entries import (
    MY_LIBRARY,
    song_entries,
    track_id,
    track_number,
    when,
)
from songelier.subsonic.protocol import (
    GENERIC,
    NOT_AUTHORIZED,
    NOT_FOUND,
    Call,
    SubsonicError,
    method,
    whole_number,
)


def playlist_number(value: str) -> int | None:
    kind, _, number = value.partition("-")
    return whole_number(number) if kind == "pl" else None


def _playlist(call: Call, value: str) -> Playlist:
    """One of the Member's own Playlists, by id: anyone else's isn't there."""
    number = playlist_number(value)
    if number is None:
        raise SubsonicError(NOT_FOUND, "There's no such playlist.")
    return own_playlist(call.db, call.me, number)


def _name(call: Call) -> str:
    """The name given for a Playlist, or nothing."""
    name = call.params.get("name", "").strip()
    if len(name) > LONGEST_NAME:
        raise SubsonicError(
            GENERIC, f"That name is too long: {LONGEST_NAME} characters at most."
        )
    return name


def _songs(values: list[str]) -> list[int]:
    numbers = [track_number(value) for value in values]
    if None in numbers:
        raise SubsonicError(NOT_FOUND, "There's no such song.")
    return [n for n in numbers if n is not None]


def _summary(
    call: Call, playlist: Playlist, songs: int, seconds: float, cover: int | None
) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "id": f"pl-{playlist.id}",
        "name": playlist.name,
        "owner": call.me.username,
        "public": False,
        "songCount": songs,
        "duration": round(seconds),
        "created": when(playlist.created_at),
        "changed": when(playlist.changed_at),
    }
    if cover:
        summary["coverArt"] = track_id(cover)
    return summary


def _with_songs(call: Call, playlist: Playlist) -> dict[str, Any]:
    """A Playlist and its songs in order, repeats included."""
    ordered = [row for _, row in playlist_songs(call.db, call.me, playlist)]
    # As getPlaylists picks it: the earliest-added song with artwork.
    cover = min((row.id for row in ordered if row.has_artwork), default=None)
    seconds = sum(row.seconds for row in ordered)
    return {
        **_summary(call, playlist, len(ordered), seconds, cover),
        "entry": song_entries(call, MY_LIBRARY, ordered),
    }


@method("getPlaylists")
def get_playlists(call: Call) -> dict[str, Any]:
    """The Member's own Playlists by name; nobody else's, Admins included."""
    username = call.params.get("username")
    if username and not is_called(call.me, username):
        raise SubsonicError(NOT_AUTHORIZED, "Playlists are only seen by their owner.")
    found = [_summary(call, *totals) for totals in own_playlists(call.db, call.me)]
    return {"playlists": {"playlist": found}}


@method("getPlaylist")
def get_playlist(call: Call) -> dict[str, Any]:
    return {"playlist": _with_songs(call, _playlist(call, call.require("id")))}


@method("createPlaylist")
def create_playlist(call: Call) -> dict[str, Any]:
    """A new Playlist with the songs given, or, with a `playlistId`, an
    existing one's songs replaced by them."""
    songs = _songs(call.every("songId"))
    name = _name(call)
    if existing := call.params.get("playlistId"):
        playlist = _playlist(call, existing)
        entries = playlist_entries(call.db, playlist)
        remove_entries_from(call.db, playlist, [e.id for e in entries])
        add_songs_to(call.db, call.me, playlist, songs)
        if name:
            rename(playlist, name)
    else:
        call.require("name")
        if not name:
            raise SubsonicError(GENERIC, "Name the playlist.")
        playlist = new_playlist(call.db, call.me, name, songs)
    call.db.commit()
    return {"playlist": _with_songs(call, playlist)}


@method("updatePlaylist")
def update_playlist(call: Call) -> dict[str, Any]:
    """Rename a Playlist, remove songs by position (counted from 0, before
    any are added) and add songs at the end. Comments and sharing are
    ignored: Playlists are their owner's alone."""
    playlist = _playlist(call, call.require("playlistId"))
    if name := _name(call):
        rename(playlist, name)
    removed = call.every("songIndexToRemove")
    if removed:
        entries = playlist_entries(call.db, playlist)
        ids = {str(place): entry.id for place, entry in enumerate(entries)}
        if not ids.keys() >= set(removed):
            raise SubsonicError(GENERIC, "There's no song at that position.")
        remove_entries_from(call.db, playlist, [ids[place] for place in removed])
    if added := _songs(call.every("songIdToAdd")):
        add_songs_to(call.db, call.me, playlist, added)
    call.db.commit()
    return {}


@method("deletePlaylist")
def delete_playlist(call: Call) -> dict[str, Any]:
    """Delete a Playlist. Its songs stay in the Library."""
    call.db.delete(_playlist(call, call.require("id")))
    call.db.commit()
    return {}
