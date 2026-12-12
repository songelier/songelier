"""The OpenSubsonic API, for phone apps (ADR-0007).

Phone apps call `/rest/<method>` (with or without `.view`), as GET or as a
form POST, and get the answer in XML, or in JSON with `f=json`. Answers are
always HTTP 200 with `status` "ok" or "failed", as the protocol has it. The
way in is an API key: as `apiKey` (the `apiKeyAuthentication` extension), or,
since no phone app offers that yet, as the password with the username, sent as
it is or as a token. The Member's own password is never accepted (ADR-0007).
Every method acts as the key's Member, with what that Member may do in the web
app.

The methods themselves call the app's other modules; this module is the
protocol (parameters, logging in, the answer envelope and errors) and the
system methods. Browsing and playing are in `subsonic_browse`; ratings, loves
and plays in `subsonic_library`; Playlists in `subsonic_playlists`.
"""

import hashlib
import hmac
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import version
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from songelier.api_keys import member_for_key, member_for_login
from songelier.auth import Db
from songelier.members import find_member, is_called
from songelier.models import Member

API_VERSION = "1.16.1"
SERVER_NAME = "songelier"
SERVER_VERSION = version("songelier")
XML_NAMESPACE = "http://subsonic.org/restapi"
EXTENSIONS = [
    {"name": "apiKeyAuthentication", "versions": [1]},
    {"name": "formPost", "versions": [1]},
]

# Error codes the protocol defines, as far as this app uses them.
GENERIC = 0
MISSING_PARAMETER = 10
WRONG_LOGIN = 40
CONFLICTING_MECHANISMS = 43
INVALID_API_KEY = 44
NOT_AUTHORIZED = 50
NOT_FOUND = 70

router = APIRouter(prefix="/rest")


class SubsonicError(Exception):
    """A failed answer, with the protocol's error code."""

    def __init__(self, code: int, message: str, help_url: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.help_url = help_url


@dataclass
class Call:
    """One call of a method: who makes it and with what parameters."""

    request: Request
    db: Session
    # Every value of each parameter, in order; some, like `id` for `star`,
    # may be given more than once.
    values: dict[str, list[str]]
    member: Member | None = None

    @property
    def params(self) -> dict[str, str]:
        """Each parameter's last value: a form value wins over the query's."""
        return {name: found[-1] for name, found in self.values.items()}

    def every(self, name: str) -> list[str]:
        return [value for value in self.values.get(name, []) if value]

    def require(self, name: str) -> str:
        value = self.params.get(name)
        if not value:
            raise SubsonicError(
                MISSING_PARAMETER, f"Required parameter is missing: {name}."
            )
        return value

    @property
    def me(self) -> Member:
        assert self.member is not None, "a public method asked who is calling"
        return self.member


# A method answers with data for the envelope, or with a file (audio, a cover).
Method = Callable[[Call], dict[str, Any] | Response]
_methods: dict[str, Method] = {}
_public: set[str] = set()


def method(name: str, *, public: bool = False) -> Callable[[Method], Method]:
    """Register a Subsonic method. Public ones need no API key."""

    def register(function: Method) -> Method:
        _methods[name] = function
        if public:
            _public.add(name)
        return function

    return register


def implemented_methods() -> list[str]:
    """The methods this server answers, for tests and the test client."""
    return sorted(_methods)


async def _params(request: Request) -> dict[str, list[str]]:
    """The query string, then the form body of a POST (the formPost
    extension), each value of each parameter."""
    values: dict[str, list[str]] = {}
    for name, value in request.query_params.multi_items():
        values.setdefault(name, []).append(value)
    if request.method == "POST":
        form = await request.form()
        for name, value in form.multi_items():
            if isinstance(value, str):
                values.setdefault(name, []).append(value)
    return values


def whole_number(value: str) -> int | None:
    """A whole number a phone app sent, or None. One too large for the
    database becomes the largest that isn't: too large for anything here."""
    if not value.isdecimal():
        return None
    return int(value) if len(value) <= 18 else 10**18


def settings_url(request: Request) -> str:
    return f"{str(request.base_url).rstrip('/')}/settings"


def _sent_password(params: dict[str, str]) -> Callable[[str], bool]:
    """Whether a key is the password the app sent: as it is (`p`, maybe
    hex-encoded as `enc:…`), or as a token, the MD5 of the password and a salt
    (`t` and `s`)."""
    password = params.get("p")
    if password is not None:
        if password.startswith("enc:"):
            try:
                password = bytes.fromhex(password[4:]).decode()
            except ValueError:
                return lambda key: False
        sent = password.encode()
        return lambda key: hmac.compare_digest(key.encode(), sent)
    token = params.get("t", "").lower().encode()
    salt = params.get("s", "")

    def matches(key: str) -> bool:
        expected = hashlib.md5((key + salt).encode()).hexdigest().encode()
        return hmac.compare_digest(expected, token)

    return matches


def _log_in(call: Call) -> Member:
    params = call.params
    key = params.get("apiKey")
    if key:
        if any(params.get(name) for name in ("u", "p", "t", "s")):
            raise SubsonicError(
                CONFLICTING_MECHANISMS,
                "Log in with either an API key or a username, not both.",
            )
        member = member_for_key(call.db, key)
        if member is None:
            raise SubsonicError(
                INVALID_API_KEY,
                "This API key isn't valid: it may have been revoked. Create a new "
                "one in Settings, under Phone apps.",
                settings_url(call.request),
            )
        return member
    username = call.require("u")
    if not params.get("p") and not (params.get("t") and params.get("s")):
        call.require("p")
    member = member_for_login(call.db, username, _sent_password(params))
    if member is None:
        raise SubsonicError(
            WRONG_LOGIN,
            "Wrong username or API key. Use an API key as the password, not your "
            "own password: create one in Settings, under Phone apps.",
            settings_url(call.request),
        )
    return member


# Not part of the web API's own schema: phone apps follow OpenSubsonic's.
@router.api_route("/{name}", methods=["GET", "HEAD", "POST"], include_in_schema=False)
def call_method(
    name: str,
    request: Request,
    db: Db,
    values: Annotated[dict[str, list[str]], Depends(_params)],
) -> Response:
    name = name.removesuffix(".view")
    call = Call(request, db, values)
    function = _methods.get(name)
    if function is None:
        failure = SubsonicError(GENERIC, f"{name} isn't supported by this server.")
        return _answer(call, _failed(failure), status.HTTP_404_NOT_FOUND)
    try:
        if name not in _public:
            call.member = _log_in(call)
        result = function(call)
        if isinstance(result, Response):
            return result
        return _answer(call, {"status": "ok", **result})
    except SubsonicError as error:
        return _answer(call, _failed(error))
    except HTTPException as error:
        # From the web app's own functions, which methods share (such as the
        # Playlist changes): "not found" is the protocol's 70, the rest 0.
        code = NOT_FOUND if error.status_code == 404 else GENERIC
        return _answer(call, _failed(SubsonicError(code, str(error.detail))))


def _failed(error: SubsonicError) -> dict[str, Any]:
    details: dict[str, Any] = {"code": error.code, "message": error.message}
    if error.help_url:
        details["helpUrl"] = error.help_url
    return {"status": "failed", "error": details}


def _answer(call: Call, body: dict[str, Any], code: int = 200) -> Response:
    """The answer envelope, in the format the caller asked for."""
    status_ = body.pop("status")
    envelope = {
        "status": status_,
        "version": API_VERSION,
        "type": SERVER_NAME,
        "serverVersion": SERVER_VERSION,
        "openSubsonic": True,
        **body,
    }
    if call.params.get("f") == "json":
        return JSONResponse({"subsonic-response": envelope}, status_code=code)
    root = _element("subsonic-response", envelope)
    root.set("xmlns", XML_NAMESPACE)
    xml = ET.tostring(root, encoding="unicode", xml_declaration=True)
    return Response(xml, status_code=code, media_type="text/xml; charset=utf-8")


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _element(tag: str, value: dict[str, Any]) -> ET.Element:
    """Subsonic's XML form of a JSON answer: plain values become attributes,
    objects child elements, and lists repeated elements of the same name. A
    "value" is the element's text, as for a genre."""
    element = ET.Element(tag)
    for key, item in value.items():
        if item is None:
            continue
        if key == "value":
            element.text = _text(item)
        elif isinstance(item, dict):
            element.append(_element(key, item))
        elif isinstance(item, list):
            for entry in item:
                if isinstance(entry, dict):
                    element.append(_element(key, entry))
                else:
                    ET.SubElement(element, key).text = _text(entry)
        else:
            element.set(key, _text(item))
    return element


# System methods.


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


# The other methods register themselves when their modules are imported.
from songelier import (  # noqa: E402, F401
    subsonic_browse,
    subsonic_library,
    subsonic_playlists,
)
