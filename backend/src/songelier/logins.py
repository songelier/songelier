"""Where a Member is logged in, in Settings: their browsers, and logging out
the others. Phone apps log in with API keys instead (api_keys.py)."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from songelier.auth import CurrentMember, current_member, valid_session
from songelier.deps import Db
from songelier.limits import forget_browsers
from songelier.mailed_codes import cancel_codes
from songelier.models import LoginSession, Member, utcnow
from songelier.tokens import hash_token

router = APIRouter(prefix="/api/me/logins", dependencies=[Depends(current_member)])


class Login(BaseModel):
    id: str
    device: str  # such as "Safari on iPhone"
    last_used_at: datetime
    here: bool  # this very browser


def _id(session: LoginSession) -> str:
    """A name for a session that is fit for an address, and so for a log."""
    return hash_token(f"login {session.token_hash}")[:16]


def _used(session: LoginSession) -> datetime:
    return session.last_used_at or session.created_at


def _sessions(db: Session, member: Member) -> list[LoginSession]:
    """The Member's sessions, the one used last first."""
    sessions = db.scalars(
        select(LoginSession).where(
            LoginSession.member_id == member.id, LoginSession.expires_at > utcnow()
        )
    )
    return sorted(sessions, key=_used, reverse=True)


@router.get("")
def list_logins(request: Request, member: CurrentMember, db: Db) -> list[Login]:
    """Where the Member is logged in: this browser, and then the others."""
    _, here = valid_session(request, db)
    logins = [
        Login(
            id=_id(session),
            device=session.device or "Unknown device",
            last_used_at=_used(session),
            here=session is here,
        )
        for session in _sessions(db, member)
    ]
    return sorted(logins, key=lambda login: not login.here)


@router.post("/log-out-others", status_code=status.HTTP_204_NO_CONTENT)
def log_out_others(request: Request, member: CurrentMember, db: Db) -> Response:
    """Log the Member out everywhere but here. Their phone apps stay."""
    _, here = valid_session(request, db)
    db.execute(
        delete(LoginSession).where(
            LoginSession.member_id == member.id,
            LoginSession.token_hash != here.token_hash,
        )
    )
    cancel_codes(db, member)
    forget_browsers(db, member, but=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{login_id}", status_code=status.HTTP_204_NO_CONTENT)
def log_out_one(login_id: str, member: CurrentMember, db: Db) -> Response:
    """Log out one of the Member's browsers, at once."""
    for session in _sessions(db, member):
        if _id(session) == login_id:
            db.delete(session)
            db.commit()
            return Response(status_code=status.HTTP_204_NO_CONTENT)
    raise HTTPException(status.HTTP_404_NOT_FOUND, "That device is logged out already.")
