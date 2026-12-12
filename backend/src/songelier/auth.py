"""Logging in: server-side sessions in a cookie, and login rate-limiting.

With a mail server (ADR-0009), logging in with a password also takes a code,
mailed to the Member's address. An invite or reset link doesn't, as it comes by
mail or from an Admin: that is the way in when mail doesn't work.
"""

import json
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from math import ceil
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, delete, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from songelier.deps import Db
from songelier.mail import Mailer, MailerDep, MailError
from songelier.mailed_codes import (
    CodeSent,
    TypedCode,
    cancel_codes,
    send_code,
    use_code,
)
from songelier.members import (
    MIN_PASSWORD_LENGTH,
    MemberColor,
    MemberError,
    Theme,
    find_member,
    hash_password,
    password_matches,
)
from songelier.models import (
    ApiKey,
    FailedLogin,
    LoginSession,
    MailRequest,
    Member,
    PasswordLink,
    utcnow,
)
from songelier.settings import Settings
from songelier.tokens import hash_token


def session_cookie(settings: Settings) -> str:
    """The session cookie's name. Browsers only take a `__Host-` cookie from
    this very address over HTTPS, so a neighbouring one (b.example.com for
    a.example.com) can't slip in a cookie of its own."""
    return "__Host-session" if settings.secure_cookies else "session"


# Rate-limiting: within the window, at most this many failed logins per
# username, and per client (a client may try several usernames).
LOGIN_WINDOW = timedelta(minutes=15)
SEEN_EVERY = timedelta(minutes=5)
MAX_FAILURES_PER_USERNAME = 5
MAX_FAILURES_PER_CLIENT = 20
# Mails with a link or a code. The window is as long as a reset link works, so
# that the last one mailed still does. Each login code allows a few guesses.
MailKind = Literal["reset", "confirm", "login"]
MAIL_WINDOW = timedelta(days=1)
MAX_MAILS_PER_USERNAME = {"reset": 5, "confirm": 5, "login": 20}
MAX_MAILS_PER_CLIENT = 20
TOO_MANY_MAILS = (
    "Too many mails were asked for. Use the newest one, or try again tomorrow."
)
TOO_MANY_CODES = (
    "Too many login codes were asked for today. Choose a new password with a link"
    " to get in, or try again tomorrow."
)


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        session_cookie(settings),
        token,
        max_age=int(settings.session_lifetime.total_seconds()),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


def valid_session(request: Request, db: Session) -> tuple[str, LoginSession]:
    """The request's session and its token, or 401."""
    token = request.cookies.get(session_cookie(_settings(request)))
    session = db.get(LoginSession, hash_token(token)) if token else None
    if token is None or session is None or session.expires_at <= utcnow():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in.")
    return token, session


def current_member(request: Request, response: Response, db: Db) -> Member:
    """The logged-in Member, or 401. Using a session extends its lifetime."""
    token, session = valid_session(request, db)
    now = utcnow()
    settings = _settings(request)
    member = session.member
    changed = _note_seen(member, now)
    # Renew at most daily, so sessions on devices in use never run out.
    if session.expires_at - now < settings.session_lifetime - timedelta(days=1):
        session.expires_at = now + settings.session_lifetime
        _set_cookie(response, token, settings)
        changed = True
    if changed:
        db.commit()
    return member


def _note_seen(member: Member, now: datetime) -> bool:
    """Note that the Member is using the app, for the Members page. At most
    every few minutes, so that requests don't all write to the database."""
    if member.last_seen_at and now - member.last_seen_at < SEEN_EVERY:
        return False
    member.last_seen_at = now
    return True


CurrentMember = Annotated[Member, Depends(current_member)]


def require_admin(reason: str) -> Callable[[Member], Member]:
    """A dependency giving the logged-in Admin. Others are refused with 403
    and the reason given, such as "Only Admins can manage Members." """

    def admin(member: CurrentMember) -> Member:
        if not member.admin:
            raise HTTPException(status.HTTP_403_FORBIDDEN, reason)
        return member

    return admin


# Routes anyone can reach.
public = APIRouter(prefix="/api")
# Everything else: a valid session is required.
protected = APIRouter(prefix="/api", dependencies=[Depends(current_member)])


class MemberOut(BaseModel):
    """The Member, as only they themselves see it."""

    username: str
    admin: bool
    email: str | None
    email_confirmed: bool
    color: MemberColor
    theme: Theme
    preferences: dict[str, Any]


class LoginRequest(BaseModel):
    username: str
    password: str


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _retry_after(
    db: Session,
    window: timedelta,
    now: datetime,
    *limits: tuple[InstrumentedAttribute[datetime], ColumnElement[bool], int],
) -> int:
    """Seconds until this may be tried again; 0 when it may be tried now. Each
    limit is the time column of what is counted, which rows, and how many."""
    waits = []
    for at, counted, limit in limits:
        times = db.scalars(
            select(at).where(counted, at > now - window).order_by(at)
        ).all()
        if len(times) >= limit:
            waits.append(times[0] + window - now)
    return max((int(w.total_seconds()) + 1 for w in waits), default=0)


def _too_many(message: str, retry_after: int) -> HTTPException:
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        message,
        headers={"Retry-After": str(retry_after)},
    )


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
    db.execute(delete(MailRequest).where(MailRequest.at <= now - MAIL_WINDOW))
    same_kind = MailRequest.kind == kind
    for_username = same_kind & (MailRequest.username == username)
    limits = [(MailRequest.at, for_username, MAX_MAILS_PER_USERNAME[kind])]
    if kind != "login":
        by_client = same_kind & (MailRequest.client == client)
        limits.append((MailRequest.at, by_client, MAX_MAILS_PER_CLIENT))
    retry_after = _retry_after(db, MAIL_WINDOW, now, *limits)
    if not retry_after:
        db.add(MailRequest(kind=kind, username=username, client=client, at=now))
    db.commit()
    if retry_after:
        raise _too_many(
            TOO_MANY_CODES if kind == "login" else TOO_MANY_MAILS, retry_after
        )


@public.post("/session")
def log_in(
    body: LoginRequest, request: Request, response: Response, db: Db, mailer: MailerDep
) -> MemberOut | CodeSent:
    """Log in, starting a session in a cookie. With a mail server it answers
    202 instead, and the code just mailed is needed too (POST /session/code)."""
    username = body.username.strip().lower()
    client = _client(request)
    now = utcnow()
    db.execute(delete(FailedLogin).where(FailedLogin.at <= now - LOGIN_WINDOW))
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))

    retry_after = _retry_after(
        db,
        LOGIN_WINDOW,
        now,
        (FailedLogin.at, FailedLogin.username == username, MAX_FAILURES_PER_USERNAME),
        (FailedLogin.at, FailedLogin.client == client, MAX_FAILURES_PER_CLIENT),
    )
    if retry_after:
        db.commit()
        minutes = ceil(retry_after / 60)
        raise _too_many(
            "Too many failed logins. Try again in"
            f" {minutes} {'minute' if minutes == 1 else 'minutes'}.",
            retry_after,
        )

    member = find_member(db, username)
    if member is None or not password_matches(member, body.password):
        db.add(FailedLogin(username=username, client=client, at=now))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password.")

    db.execute(delete(FailedLogin).where(FailedLogin.username == username))
    if mailer.on:
        db.commit()
        response.status_code = status.HTTP_202_ACCEPTED
        return _mail_login_code(db, request, mailer, member)
    start_session(db, request, response, member)
    return MemberOut.model_validate(member, from_attributes=True)


def _mail_login_code(
    db: Session, request: Request, mailer: Mailer, member: Member
) -> CodeSent:
    """Mail a code to a Member who gave the right password."""
    if member.email is None:
        # They can't add one here, or a leaked password would be enough.
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Logging in takes a code sent by email, and you have no email address"
            " here yet. Ask an Admin to add it.",
        )
    limit_mail_requests(db, request, "login", member.username)
    try:
        sent = send_code(db, mailer, member, "login", member.email)
    except MailError as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"The code for logging in couldn't be mailed. {error}"
            " An Admin can give you a link to get in.",
        ) from None
    return sent.model_copy(update={"mailed_to": _partly_hidden(sent.mailed_to)})


def _partly_hidden(email: str) -> str:
    """Enough of an address for its owner to know which mailbox to look in."""
    name, _, domain = email.rpartition("@")
    return f"{name[0]}…@{domain}"


@public.post("/session/code")
def log_in_with_code(
    body: TypedCode, request: Request, response: Response, db: Db
) -> MemberOut:
    """Finish logging in with the code just mailed."""
    used = use_code(db, "login", body)
    member = db.get_one(Member, used.member_id)
    if used.email == member.email:
        member.email_confirmed = True
    start_session(db, request, response, member)
    return MemberOut.model_validate(member, from_attributes=True)


def start_session(
    db: Session, request: Request, response: Response, member: Member
) -> None:
    """Log the Member in on this browser, and commit."""
    now = utcnow()
    token = secrets.token_urlsafe(32)
    settings = _settings(request)
    db.add(
        LoginSession(
            token_hash=hash_token(token),
            member_id=member.id,
            created_at=now,
            expires_at=now + settings.session_lifetime,
        )
    )
    _note_seen(member, now)
    db.commit()
    _set_cookie(response, token, settings)


def log_out_everywhere(db: Session, member: Member) -> None:
    """End all the Member's sessions and revoke their API keys, for one who may
    have lost control of their account or their phone (ADR-0007). A login that
    still waits for its code ends too."""
    cancel_codes(db, member)
    db.execute(delete(LoginSession).where(LoginSession.member_id == member.id))
    db.execute(delete(ApiKey).where(ApiKey.member_id == member.id))


@public.delete("/session", status_code=status.HTTP_204_NO_CONTENT)
def log_out(request: Request, response: Response, db: Db) -> None:
    """End this browser's session on the server."""
    settings = _settings(request)
    token = request.cookies.get(session_cookie(settings))
    if token:
        db.execute(
            delete(LoginSession).where(LoginSession.token_hash == hash_token(token))
        )
        db.commit()
    response.delete_cookie(
        session_cookie(settings),
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
    )


@protected.get("/me")
def me(member: CurrentMember) -> MemberOut:
    """Who is logged in."""
    return MemberOut.model_validate(member, from_attributes=True)


class SettingsUpdate(BaseModel):
    color: MemberColor | None = None
    theme: Theme | None = None


@protected.patch("/me")
def update_my_settings(
    body: SettingsUpdate, member: CurrentMember, db: Db
) -> MemberOut:
    """Change the logged-in Member's own settings (colour, theme)."""
    if body.color is not None:
        member.color = body.color
    if body.theme is not None:
        member.theme = body.theme
    db.commit()
    return MemberOut.model_validate(member, from_attributes=True)


# Room for every list's columns and sort order, and more, but not for abuse.
MAX_PREFERENCES_BYTES = 16 * 1024


@protected.patch("/me/preferences")
def update_my_preferences(
    body: dict[str, Any], member: CurrentMember, db: Db
) -> dict[str, Any]:
    """Save some of the logged-in Member's preferences: each top-level key
    given replaces the one saved, and null removes it. Returns them all."""
    merged = {**member.preferences, **body}
    merged = {key: value for key, value in merged.items() if value is not None}
    if len(json.dumps(merged)) > MAX_PREFERENCES_BYTES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Preferences are too big.")
    member.preferences = merged
    db.commit()
    return merged


# How a Member's song lists look: columns, sort orders and the view the app
# opens on. "Reset views" forgets them, and leaves any other preference.
VIEW_PREFERENCES = ("columns", "sort", "view")


def reset_views(member: Member) -> dict[str, Any]:
    """Forget how the Member's song lists look, back to the defaults."""
    member.preferences = {
        key: value
        for key, value in member.preferences.items()
        if key not in VIEW_PREFERENCES
    }
    return member.preferences


@protected.post("/me/preferences/reset-views")
def reset_my_views(member: CurrentMember, db: Db) -> dict[str, Any]:
    """Put the logged-in Member's views back to the defaults. Returns the
    preferences left."""
    left = reset_views(member)
    db.commit()
    return left


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)


@protected.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_my_password(
    body: PasswordChange, request: Request, member: CurrentMember, db: Db
) -> None:
    """Change the logged-in Member's password. Other devices are logged out,
    and a reset link stops working."""
    if not password_matches(member, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong.")
    try:
        member.password_hash = hash_password(body.new_password)
    except MemberError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    this_session = hash_token(request.cookies[session_cookie(_settings(request))])
    db.execute(
        delete(LoginSession).where(
            LoginSession.member_id == member.id,
            LoginSession.token_hash != this_session,
        )
    )
    db.execute(delete(PasswordLink).where(PasswordLink.member_id == member.id))
    cancel_codes(db, member)
    db.commit()
