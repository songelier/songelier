"""The OpenSubsonic API, for phone apps (ADR-0007).

Phone apps call `/rest/<method>` (with or without `.view`), as GET or as a
form POST, and get the answer in XML, or in JSON with `f=json`. Answers are
always HTTP 200 with `status` "ok" or "failed", as the protocol has it. The
way in is an API key: as `apiKey` (the `apiKeyAuthentication` extension), or,
since no phone app offers that yet, as the password with the username, sent as
it is or as a token. The Member's own password is never accepted (ADR-0007).
Every method acts as the key's Member, with what that Member may do in the web
app.

This module is the protocol: parameters, logging in, the answer envelope and
errors. The methods are in the package's other modules, which register them
here and call the app's other modules.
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

from songelier.api_keys import PHONE_APPS_OFF, member_for_key, member_for_login
from songelier.deps import Db
from songelier.errors import DomainError, NotFound
from songelier.models import Member
from songelier.vault import Vault

API_VERSION = "1.16.1"
SERVER_NAME = "songelier"
SERVER_VERSION = version("songelier")
XML_NAMESPACE = "http://subsonic.org/restapi"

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


def _refuse_when_off(vault: Vault, code: int) -> None:
    if not vault.on:
        raise SubsonicError(code, PHONE_APPS_OFF)


def _log_in(call: Call) -> Member:
    params = call.params
    vault: Vault = call.request.app.state.vault
    key = params.get("apiKey")
    if key:
        if any(params.get(name) for name in ("u", "p", "t", "s")):
            raise SubsonicError(
                CONFLICTING_MECHANISMS,
                "Log in with either an API key or a username, not both.",
            )
        member = member_for_key(call.db, vault, key)
        if member is None:
            _refuse_when_off(vault, INVALID_API_KEY)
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
    member = member_for_login(call.db, vault, username, _sent_password(params))
    if member is None:
        _refuse_when_off(vault, WRONG_LOGIN)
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
    except DomainError as error:
        code = NOT_FOUND if isinstance(error, NotFound) else GENERIC
        return _answer(call, _failed(SubsonicError(code, str(error))))
    except HTTPException as error:
        # From functions that the web's routes share and that aren't in the
        # domain yet, such as streaming a song.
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
