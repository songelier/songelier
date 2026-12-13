"""Sessions: where Members are logged in. Phone apps log in with API keys instead
(api_keys.py).

A browser holds its session's token in a cookie. Only its hash is stored.
"""

import secrets
from datetime import datetime, timedelta
from typing import NamedTuple

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from songelier.errors import NotFound, NotLoggedIn
from songelier.people.devices import describe
from songelier.people.limits import forget_browsers, remember_browser
from songelier.people.mailed_codes import cancel_codes
from songelier.people.tokens import hash_token
from songelier.people.visitors import Visitor
from songelier.storage.models import ApiKey, LoginSession, Member, utcnow

SEEN_EVERY = timedelta(minutes=5)


def valid_session(db: Session, visitor: Visitor) -> LoginSession:
    """The visitor's session, or NotLoggedIn."""
    token = visitor.session
    session = db.get(LoginSession, hash_token(token)) if token else None
    if session is None or session.expires_at <= utcnow():
        raise NotLoggedIn("Not logged in.")
    return session


class Used(NamedTuple):
    member: Member
    renewed: bool  # it lasts longer now, and so must its cookie


def use_session(db: Session, visitor: Visitor, lifetime: timedelta) -> Used:
    """Who the visitor is logged in as, or NotLoggedIn. Using a session extends
    its lifetime."""
    session = valid_session(db, visitor)
    now = utcnow()
    member = session.member
    changed = _note_used(visitor, session, now)
    # Renew at most daily, so sessions on devices in use never run out.
    renewed = session.expires_at - now < lifetime - timedelta(days=1)
    if renewed:
        session.expires_at = now + lifetime
    if changed or renewed:
        db.commit()
    return Used(member, renewed)


def _note_used(visitor: Visitor, session: LoginSession, now: datetime) -> bool:
    """Note that the Member is using the app, for the Members page, and where,
    for their Settings. At most every few minutes, so that requests don't all
    write to the database."""
    if session.last_used_at and now - session.last_used_at < SEEN_EVERY:
        return False
    session.last_used_at = session.member.last_seen_at = now
    session.device = describe(visitor.user_agent)
    return True


class NewSession(NamedTuple):
    """The tokens the browser has to keep."""

    token: str
    browser: str


def start_session(
    db: Session, visitor: Visitor, member: Member, lifetime: timedelta
) -> NewSession:
    """Log the Member in on this browser, and commit."""
    now = utcnow()
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    # The browser forgets the session it had, whoever's it was.
    _end(db, visitor)
    browser = remember_browser(db, visitor, member)
    session = LoginSession(
        token_hash=hash_token(token),
        member=member,
        created_at=now,
        expires_at=now + lifetime,
    )
    db.add(session)
    _note_used(visitor, session, now)
    db.commit()
    return NewSession(token, browser)


def _end(db: Session, visitor: Visitor) -> None:
    if visitor.session:
        db.execute(
            delete(LoginSession).where(
                LoginSession.token_hash == hash_token(visitor.session)
            )
        )


def log_out(db: Session, visitor: Visitor) -> None:
    """End this browser's session, if it has one, and commit."""
    _end(db, visitor)
    db.commit()


def log_out_everywhere(db: Session, member: Member) -> None:
    """End all the Member's sessions and revoke their API keys, for one who may
    have lost control of their account or their phone (ADR-0007). A login that
    still waits for its code ends too, and none of their browsers is known."""
    cancel_codes(db, member)
    forget_browsers(db, member)
    db.execute(delete(LoginSession).where(LoginSession.member_id == member.id))
    db.execute(delete(ApiKey).where(ApiKey.member_id == member.id))


def log_out_elsewhere(db: Session, member: Member, visitor: Visitor) -> None:
    """End the Member's sessions in other browsers than this one, also a login
    that still waits for its code, and know none of those browsers. Their phone
    apps stay."""
    here = valid_session(db, visitor)
    db.execute(
        delete(LoginSession).where(
            LoginSession.member_id == member.id,
            LoginSession.token_hash != here.token_hash,
        )
    )
    cancel_codes(db, member)
    forget_browsers(db, member, but=visitor)


# Where a Member is logged in, for their Settings.


def public_id(session: LoginSession) -> str:
    """A name for a session that is fit for an address, and so for a log."""
    return hash_token(f"login {session.token_hash}")[:16]


def last_used(session: LoginSession) -> datetime:
    return session.last_used_at or session.created_at


def sessions_of(db: Session, member: Member) -> list[LoginSession]:
    """The Member's sessions, the one used last first."""
    sessions = db.scalars(
        select(LoginSession).where(
            LoginSession.member_id == member.id, LoginSession.expires_at > utcnow()
        )
    )
    return sorted(sessions, key=last_used, reverse=True)


def log_out_one(db: Session, member: Member, session_id: str) -> None:
    """End one of the Member's sessions, by its public id, and commit."""
    for session in sessions_of(db, member):
        if public_id(session) == session_id:
            db.delete(session)
            db.commit()
            return
    raise NotFound("That device is logged out already.")
