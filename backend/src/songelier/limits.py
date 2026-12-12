"""How often someone may try to log in, or ask for a mail.

A browser where a Member has logged in is known for that Member: only its own
wrong passwords count against it. So a stranger who guesses, or who wants to
keep a Member out, only slows down browsers the Member hasn't used. Those are
limited together too, as guesses can come from many addresses. A reset link has
no such limit, and so is always a way in.
"""

import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from ipaddress import IPv6Address, IPv6Network, ip_address
from math import ceil
from typing import Literal

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.orm import Session

from songelier.models import FailedLogin, KnownBrowser, MailRequest, Member, utcnow
from songelier.settings import Settings
from songelier.tokens import hash_token

logger = logging.getLogger(__name__)

QUARTER = timedelta(minutes=15)
DAY = timedelta(days=1)

# Wrong passwords allowed within a quarter of an hour, or a day.
MAX_IN_KNOWN_BROWSER = 5  # in a quarter
MAX_PER_USERNAME_AND_CLIENT = 5  # in a quarter
MAX_PER_USERNAME_AND_CLIENT_A_DAY = 20
MAX_PER_CLIENT = 20  # in a quarter; a client may try several usernames
MAX_PER_USERNAME_A_DAY = 100
# How long a browser stays known without a login there.
BROWSER_KEPT = timedelta(days=365)

# Mails with a link or a code, a day: as long as a reset link works, so that
# the last one mailed still does. Each login code allows a few guesses.
MailKind = Literal["reset", "confirm", "login"]
MAX_MAILS_PER_USERNAME = {"reset": 5, "confirm": 5, "login": 20}
MAX_MAILS_PER_CLIENT = 20
TOO_MANY_MAILS = (
    "Too many mails were asked for. Use the newest one, or try again tomorrow."
)
TOO_MANY_CODES = (
    "Too many login codes were asked for today. Choose a new password with a link"
    " to get in, or try again tomorrow."
)


@dataclass(frozen=True)
class _Limit:
    """At most this many of the rows counted, within the window."""

    table: type[FailedLogin] | type[MailRequest]
    counted: ColumnElement[bool]
    most: int
    window: timedelta


def _retry_after(db: Session, now: datetime, limits: list[_Limit]) -> int:
    """Seconds until this may be tried again; 0 when it may be tried now."""
    waits = []
    for limit in limits:
        times = db.scalars(
            select(limit.table.at)
            .where(limit.counted, limit.table.at > now - limit.window)
            .order_by(limit.table.at.desc())
            .limit(limit.most)
        ).all()
        if len(times) == limit.most:
            waits.append(times[-1] + limit.window - now)
    return max((int(w.total_seconds()) + 1 for w in waits), default=0)


def _too_many(message: str, retry_after: int) -> HTTPException:
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        message,
        headers={"Retry-After": str(retry_after)},
    )


def _client(request: Request) -> str:
    """Where a request comes from, to count by. A whole IPv6 network is one
    client, as anyone who has one has all its addresses to themselves."""
    host = request.client.host if request.client else "unknown"
    try:
        address = ip_address(host)
    except ValueError:
        return host
    if isinstance(address, IPv6Address):
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return str(IPv6Network((int(address), 64), strict=False))
    return host


# Logging in.


@dataclass(frozen=True)
class LoginAttempt:
    username: str  # lowercased, and not always a Member's
    client: str
    browser: str | None  # the hash of its token, if known for this username

    @property
    def counted(self) -> ColumnElement[bool]:
        """The failed logins by whoever this is."""
        if self.browser:
            same = FailedLogin.browser == self.browser
        else:
            same = FailedLogin.browser.is_(None) & (FailedLogin.client == self.client)
        return same & (FailedLogin.username == self.username)


def start_attempt(
    db: Session, request: Request, username: str, member: Member | None
) -> LoginAttempt:
    """Let someone try to log in, or refuse with 429 after too many wrong
    passwords. The same for a username that doesn't exist.

    It counts as failed until forget_failures, so that many tries at the same
    moment can't get past the limit. Deleting locks the database for others
    until the commit, so each sees the ones before it."""
    now = utcnow()
    db.execute(delete(FailedLogin).where(FailedLogin.at <= now - DAY))
    attempt = LoginAttempt(
        username=username.strip().lower(),
        client=_client(request),
        browser=_known_browser(db, request, member),
    )
    mine = attempt.counted
    if attempt.browser:
        limits = [_Limit(FailedLogin, mine, MAX_IN_KNOWN_BROWSER, QUARTER)]
    else:
        unknown = FailedLogin.browser.is_(None)
        same_client = unknown & (FailedLogin.client == attempt.client)
        same_username = unknown & (FailedLogin.username == attempt.username)
        limits = [
            _Limit(FailedLogin, mine, MAX_PER_USERNAME_AND_CLIENT, QUARTER),
            _Limit(FailedLogin, mine, MAX_PER_USERNAME_AND_CLIENT_A_DAY, DAY),
            _Limit(FailedLogin, same_client, MAX_PER_CLIENT, QUARTER),
            _Limit(FailedLogin, same_username, MAX_PER_USERNAME_A_DAY, DAY),
        ]
    if retry_after := _retry_after(db, now, limits):
        db.commit()
        log_failure("Login refused after too many failed ones", request, member)
        raise _too_many(
            f"Too many failed logins. {_try_again(retry_after)}", retry_after
        )
    db.add(
        FailedLogin(
            username=attempt.username,
            client=attempt.client,
            browser=attempt.browser,
            at=now,
        )
    )
    db.commit()
    return attempt


def _try_again(seconds: int) -> str:
    minutes = ceil(seconds / 60)
    if minutes <= 60:
        return f"Try again in {minutes} {'minute' if minutes == 1 else 'minutes'}."
    return (
        f"Try again in {ceil(minutes / 60)} hours, or choose a new password with a"
        " link to get in now."
    )


def forget_failures(db: Session, attempt: LoginAttempt) -> None:
    """After the right password, neither this attempt nor earlier typing
    mistakes count. Guesses from elsewhere still do."""
    db.execute(delete(FailedLogin).where(attempt.counted))


def log_failure(what: str, request: Request, member: Member | None) -> None:
    """For whoever runs the instance, to be alerted or to block an address.
    Not what was typed for a username nobody has: it may be a password."""
    name = member.username if member else "an unknown username"
    address = request.client.host if request.client else "unknown"
    logger.warning("%s: %s, from %s", what, name, address)


# Known browsers.


def _browser_cookie(settings: Settings) -> str:
    return "__Host-browser" if settings.secure_cookies else "browser"


def _known_browser(db: Session, request: Request, member: Member | None) -> str | None:
    """The hash of the browser's token, if the Member has logged in there."""
    token = request.cookies.get(_browser_cookie(request.app.state.settings))
    if token is None or member is None:
        return None
    known = db.get(KnownBrowser, (hash_token(token), member.id))
    if known is None or known.used_at <= utcnow() - BROWSER_KEPT:
        return None
    return known.token_hash


def remember_browser(
    db: Session, request: Request, response: Response, member: Member
) -> None:
    """The Member logged in here, so this browser is known for them. Several
    Members may share one. Its token is no way in: it only tells browsers
    apart."""
    now = utcnow()
    db.execute(delete(KnownBrowser).where(KnownBrowser.used_at <= now - BROWSER_KEPT))
    settings: Settings = request.app.state.settings
    token = request.cookies.get(_browser_cookie(settings))
    if token is None or not db.scalar(
        select(KnownBrowser.token_hash)
        .where(KnownBrowser.token_hash == hash_token(token))
        .limit(1)
    ):
        token = secrets.token_urlsafe(32)
    db.merge(
        KnownBrowser(token_hash=hash_token(token), member_id=member.id, used_at=now)
    )
    response.set_cookie(
        _browser_cookie(settings),
        token,
        max_age=int(BROWSER_KEPT.total_seconds()),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def forget_browsers(db: Session, member: Member, but: Request | None = None) -> None:
    """The Member's browsers are no longer known, except the one making this
    request when it is given."""
    this_one = _known_browser(db, but, member) if but else None
    db.execute(
        delete(KnownBrowser).where(
            KnownBrowser.member_id == member.id, KnownBrowser.token_hash != this_one
        )
        if this_one
        else delete(KnownBrowser).where(KnownBrowser.member_id == member.id)
    )


# Mail.


def limit_mail_requests(
    db: Session, request: Request, kind: MailKind, username: str
) -> None:
    """Count a request for a mail, or refuse it with 429 when there were too
    many. The same for a username that doesn't exist, so it tells nothing.

    Login codes aren't limited per client: they take the right password, and a
    household may share one address."""
    username = username.strip().lower()
    client = _client(request)
    now = utcnow()
    db.execute(delete(MailRequest).where(MailRequest.at <= now - DAY))
    same_kind = MailRequest.kind == kind
    for_username = same_kind & (MailRequest.username == username)
    limits = [_Limit(MailRequest, for_username, MAX_MAILS_PER_USERNAME[kind], DAY)]
    if kind != "login":
        by_client = same_kind & (MailRequest.client == client)
        limits.append(_Limit(MailRequest, by_client, MAX_MAILS_PER_CLIENT, DAY))
    retry_after = _retry_after(db, now, limits)
    if not retry_after:
        db.add(MailRequest(kind=kind, username=username, client=client, at=now))
    db.commit()
    if retry_after:
        raise _too_many(
            TOO_MANY_CODES if kind == "login" else TOO_MANY_MAILS, retry_after
        )
