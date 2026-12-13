"""Logging in: server-side sessions in a cookie. How often someone may try is
in limits.py.

With a mail server (ADR-0009), logging in with a password also takes a code,
mailed to the Member's address. An invite or reset link doesn't, as it comes by
mail or from an Admin: that is the way in when mail doesn't work.
"""

import json
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import delete
from sqlalchemy.orm import Session

from songelier.deps import Db, MailerDep
from songelier.devices import describe
from songelier.limits import (
    forget_browsers,
    forget_failures,
    limit_mail_requests,
    log_failure,
    remember_browser,
    start_attempt,
)
from songelier.mail import Mailer, MailError
from songelier.mailed_codes import (
    CodeSent,
    TypedCode,
    cancel_codes,
    send_code,
    use_code,
)
from songelier.members import (
    MemberColor,
    Theme,
    find_member,
    password_matches,
)
from songelier.models import (
    ApiKey,
    LoginSession,
    Member,
    PasswordLink,
    utcnow,
)
from songelier.passwords import PasswordError, hash_password
from songelier.settings import Settings
from songelier.tokens import hash_token


def session_cookie(settings: Settings) -> str:
    """The session cookie's name. Browsers only take a `__Host-` cookie from
    this very address over HTTPS, so a neighbouring one (b.example.com for
    a.example.com) can't slip in a cookie of its own."""
    return "__Host-session" if settings.secure_cookies else "session"


SEEN_EVERY = timedelta(minutes=5)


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
    changed = _note_used(request, session, now)
    # Renew at most daily, so sessions on devices in use never run out.
    if session.expires_at - now < settings.session_lifetime - timedelta(days=1):
        session.expires_at = now + settings.session_lifetime
        _set_cookie(response, token, settings)
        changed = True
    if changed:
        db.commit()
    return member


def _note_used(request: Request, session: LoginSession, now: datetime) -> bool:
    """Note that the Member is using the app, for the Members page, and where,
    for their Settings. At most every few minutes, so that requests don't all
    write to the database."""
    if session.last_used_at and now - session.last_used_at < SEEN_EVERY:
        return False
    session.last_used_at = session.member.last_seen_at = now
    session.device = describe(request.headers.get("User-Agent"))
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
    username: str = Field(max_length=200)
    password: str


@public.post("/session")
def log_in(
    body: LoginRequest, request: Request, response: Response, db: Db, mailer: MailerDep
) -> MemberOut | CodeSent:
    """Log in, starting a session in a cookie. With a mail server it answers
    202 instead, and the code just mailed is needed too (POST /session/code)."""
    member = find_member(db, body.username)
    attempt = start_attempt(db, request, body.username, member)
    if member is None or not password_matches(member, body.password):
        log_failure("Failed login", request, member)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password.")

    forget_failures(db, attempt)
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
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    # The browser forgets the session it had, whoever's it was.
    if replaced := request.cookies.get(session_cookie(settings)):
        db.execute(
            delete(LoginSession).where(LoginSession.token_hash == hash_token(replaced))
        )
    remember_browser(db, request, response, member)
    session = LoginSession(
        token_hash=hash_token(token),
        member=member,
        created_at=now,
        expires_at=now + settings.session_lifetime,
    )
    db.add(session)
    _note_used(request, session, now)
    db.commit()
    _set_cookie(response, token, settings)


def log_out_everywhere(db: Session, member: Member) -> None:
    """End all the Member's sessions and revoke their API keys, for one who may
    have lost control of their account or their phone (ADR-0007). A login that
    still waits for its code ends too, and none of their browsers is known."""
    cancel_codes(db, member)
    forget_browsers(db, member)
    db.execute(delete(LoginSession).where(LoginSession.member_id == member.id))
    db.execute(delete(ApiKey).where(ApiKey.member_id == member.id))


def log_out_elsewhere(db: Session, member: Member, request: Request) -> None:
    """End the Member's sessions in other browsers than this one, also a login
    that still waits for its code, and know none of those browsers. Their phone
    apps stay."""
    _, here = valid_session(request, db)
    db.execute(
        delete(LoginSession).where(
            LoginSession.member_id == member.id,
            LoginSession.token_hash != here.token_hash,
        )
    )
    cancel_codes(db, member)
    forget_browsers(db, member, but=request)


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
    new_password: str


@protected.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_my_password(
    body: PasswordChange, request: Request, member: CurrentMember, db: Db
) -> None:
    """Change the logged-in Member's password. Other devices are logged out,
    and a reset link stops working."""
    if not password_matches(member, body.current_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is wrong.")
    try:
        member.password_hash = hash_password(body.new_password, member.username)
    except PasswordError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    log_out_elsewhere(db, member, request)
    db.execute(delete(PasswordLink).where(PasswordLink.member_id == member.id))
    db.commit()
