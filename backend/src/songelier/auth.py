"""Logging in: server-side sessions in a cookie, and login rate-limiting."""

import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from songelier.deps import Db
from songelier.members import (
    MIN_PASSWORD_LENGTH,
    MemberColor,
    MemberError,
    Theme,
    clean_email,
    find_member,
    hash_password,
    password_matches,
)
from songelier.models import (
    ApiKey,
    FailedLogin,
    LoginSession,
    Member,
    PasswordLink,
    utcnow,
)
from songelier.settings import Settings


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


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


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
    color: MemberColor
    theme: Theme
    preferences: dict[str, Any]


class LoginRequest(BaseModel):
    username: str
    password: str


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _retry_after(db: Session, username: str, client: str, now: datetime) -> int:
    """Seconds until this login may be tried again; 0 when it may be tried now."""
    since = now - LOGIN_WINDOW
    waits = []
    for column, value, limit in (
        (FailedLogin.username, username, MAX_FAILURES_PER_USERNAME),
        (FailedLogin.client, client, MAX_FAILURES_PER_CLIENT),
    ):
        failures = db.scalars(
            select(FailedLogin.at)
            .where(column == value, FailedLogin.at > since)
            .order_by(FailedLogin.at)
        ).all()
        if len(failures) >= limit:
            waits.append(failures[0] + LOGIN_WINDOW - now)
    return max((int(w.total_seconds()) + 1 for w in waits), default=0)


@public.post("/session")
def log_in(
    body: LoginRequest, request: Request, response: Response, db: Db
) -> MemberOut:
    """Log in, starting a session in a cookie."""
    username = body.username.strip().lower()
    client = _client(request)
    now = utcnow()
    db.execute(delete(FailedLogin).where(FailedLogin.at <= now - LOGIN_WINDOW))
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))

    retry_after = _retry_after(db, username, client, now)
    if retry_after:
        db.commit()
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed logins. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    member = find_member(db, username)
    if member is None or not password_matches(member, body.password):
        db.add(FailedLogin(username=username, client=client, at=now))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password.")

    db.execute(delete(FailedLogin).where(FailedLogin.username == username))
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
    have lost control of their account or their phone (ADR-0007)."""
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
    db.commit()


class EmailChange(BaseModel):
    current_password: str
    email: str | None


@protected.put("/me/email")
def change_my_email(body: EmailChange, member: CurrentMember, db: Db) -> MemberOut:
    """Change or remove the logged-in Member's email address. It takes their
    password, as links into their account will be sent there (ADR-0009)."""
    if not password_matches(member, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong.")
    try:
        member.email = clean_email(body.email)
    except MemberError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    db.commit()
    return MemberOut.model_validate(member, from_attributes=True)
