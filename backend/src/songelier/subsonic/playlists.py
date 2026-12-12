"""A Member's Playlists in a phone app: listing, playing, making and changing
them (ADR-0007).

The changes go through the web app's own Playlist functions (`playlists.py`),
so they show at once in either. Only the Member's own Playlists are reachable.
Songs added land in the Member's Library, and a song a Playlist already holds
is simply added again (ADR-0001): the protocol has no way to ask, as the web
app does. Playlist ids are `pl-<id>`.
"""

from typing import Any

from sqlalchemy import func, select

from songelier.members import is_called
from songelier.models import Playlist, PlaylistEntry, Track
from songelier.playlists import (
    add_songs_to,
    new_playlist,
    own_playlist,
    playlist_entries,
    remove_entries_from,
    rename,
)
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
from songelier.track_lists import tracks_by_id


def playlist_number(value: str) -> int | None:
    kind, _, number = value.partition("-")
    return whole_number(number) if kind == "pl" else None


def _playlist(call: Call, value: str) -> Playlist:
    """One of the Member's own Playlists, by id: anyone else's isn't there."""
    number = playlist_number(value)
    if number is None:
        raise SubsonicError(NOT_FOUND, "There's no such playlist.")
    return own_playlist(call.db, call.me, number)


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
    numbers = [entry.track_id for entry in playlist_entries(call.db, playlist)]
    rows = {row.id: row for row in tracks_by_id(call.db, call.me, list(set(numbers)))}
    ordered = [rows[n] for n in numbers if n in rows]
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
    rows = call.db.execute(
        select(
            Playlist,
            func.count(PlaylistEntry.id),
            func.coalesce(func.sum(Track.seconds), 0.0),
            func.min(Track.id).filter(Track.has_artwork),
        )
        .outerjoin(PlaylistEntry, PlaylistEntry.playlist_id == Playlist.id)
        .outerjoin(Track, Track.id == PlaylistEntry.track_id)
        .where(Playlist.member_id == call.me.id)
        .group_by(Playlist.id)
        .order_by(func.lower(Playlist.name), Playlist.id)
    ).all()
    found = [_summary(call, *row) for row in rows]
    return {"playlists": {"playlist": found}}


@method("getPlaylist")
def get_playlist(call: Call) -> dict[str, Any]:
    return {"playlist": _with_songs(call, _playlist(call, call.require("id")))}


@method("createPlaylist")
def create_playlist(call: Call) -> dict[str, Any]:
    """A new Playlist with the songs given, or, with a `playlistId`, an
    existing one's songs replaced by them."""
    songs = _songs(call.every("songId"))
    if existing := call.params.get("playlistId"):
        playlist = _playlist(call, existing)
        entries = playlist_entries(call.db, playlist)
        remove_entries_from(call.db, playlist, [e.id for e in entries])
        add_songs_to(call.db, call.me, playlist, songs)
        if name := call.params.get("name", "").strip():
            rename(playlist, name)
    else:
        name = call.require("name").strip()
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
    if name := call.params.get("name", "").strip():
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
