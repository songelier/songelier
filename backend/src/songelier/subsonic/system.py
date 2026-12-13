"""What a phone app asks about the server and about the Member logging in."""

from typing import Any

from songelier.people.members import find_member, is_called
from songelier.subsonic.protocol import (
    NOT_AUTHORIZED,
    NOT_FOUND,
    Call,
    SubsonicError,
    method,
)

EXTENSIONS = [
    {"name": "apiKeyAuthentication", "versions": [1]},
    {"name": "formPost", "versions": [1]},
]


@method("ping")
def ping(call: Call) -> dict[str, Any]:
    return {}


@method("getLicense")
def get_license(call: Call) -> dict[str, Any]:
    return {"license": {"valid": True}}


@method("getOpenSubsonicExtensions", public=True)
def get_extensions(call: Call) -> dict[str, Any]:
    return {"openSubsonicExtensions": EXTENSIONS}


@method("tokenInfo")
def token_info(call: Call) -> dict[str, Any]:
    return {"tokenInfo": {"username": call.me.username}}


@method("getUser")
def get_user(call: Call) -> dict[str, Any]:
    """A Member and what they may do from a phone app. Members may ask about
    themselves, Admins about anyone."""
    username = call.require("username")
    if not is_called(call.me, username) and not call.me.admin:
        raise SubsonicError(NOT_AUTHORIZED, "Only Admins can look up other Members.")
    member = find_member(call.db, username)
    if member is None:
        raise SubsonicError(NOT_FOUND, f"There's no Member called {username}.")
    # Settings, uploads and the rest stay in the web app (ADR-0007).
    return {
        "user": {
            "username": member.username,
            "scrobblingEnabled": True,
            "adminRole": member.admin,
            "settingsRole": False,
            "downloadRole": True,
            "uploadRole": False,
            "playlistRole": True,
            "coverArtRole": True,
            "commentRole": False,
            "podcastRole": False,
            "streamRole": True,
            "jukeboxRole": False,
            "shareRole": False,
            "videoConversionRole": False,
        }
    }
