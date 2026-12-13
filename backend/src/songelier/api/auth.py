"""Who is logged in, for the routes: the cookies, and what they say about whoever
makes a request. The rules are in `people/sessions.py` and `people/limits.py`."""

from collections.abc import Callable
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request, Response

from songelier.deps import Db, SettingsDep
from songelier.errors import NotAllowed
from songelier.people import sessions
from songelier.people.limits import BROWSER_KEPT
from songelier.people.visitors import Visitor
from songelier.settings import Settings
from songelier.storage.models import Member


def session_cookie(settings: Settings) -> str:
    """The session cookie's name. Browsers only take a `__Host-` cookie from
    this very address over HTTPS, so a neighbouring one (b.example.com for
    a.example.com) can't slip in a cookie of its own."""
    return "__Host-session" if settings.secure_cookies else "session"


def _browser_cookie(settings: Settings) -> str:
    return "__Host-browser" if settings.secure_cookies else "browser"


def visitor_of(request: Request) -> Visitor:
    settings: Settings = request.app.state.settings
    return Visitor(
        address=request.client.host if request.client else "unknown",
        user_agent=request.headers.get("User-Agent"),
        session=request.cookies.get(session_cookie(settings)),
        browser=request.cookies.get(_browser_cookie(settings)),
    )


VisitorDep = Annotated[Visitor, Depends(visitor_of)]


def _set_cookie(
    response: Response, settings: Settings, name: str, token: str, lasts: timedelta
) -> None:
    response.set_cookie(
        name,
        token,
        max_age=int(lasts.total_seconds()),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def _set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    lasts = settings.session_lifetime
    _set_cookie(response, settings, session_cookie(settings), token, lasts)


def start_session(
    db: Db, visitor: Visitor, response: Response, settings: Settings, member: Member
) -> None:
    """Log the Member in on this browser, and commit."""
    new = sessions.start_session(db, visitor, member, settings.session_lifetime)
    name = _browser_cookie(settings)
    _set_cookie(response, settings, name, new.browser, BROWSER_KEPT)
    _set_session_cookie(response, settings, new.token)


def forget_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        session_cookie(settings),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def current_member(
    visitor: VisitorDep, response: Response, db: Db, settings: SettingsDep
) -> Member:
    """The logged-in Member, or 401. Using a session extends its lifetime."""
    member, renewed = sessions.use_session(db, visitor, settings.session_lifetime)
    if renewed and visitor.session:
        _set_session_cookie(response, settings, visitor.session)
    return member


CurrentMember = Annotated[Member, Depends(current_member)]


def require_admin(reason: str) -> Callable[[Member], Member]:
    """A dependency giving the logged-in Admin. Others are refused with 403
    and the reason given, such as "Only Admins can manage Members." """

    def admin(member: CurrentMember) -> Member:
        if not member.admin:
            raise NotAllowed(reason)
        return member

    return admin
