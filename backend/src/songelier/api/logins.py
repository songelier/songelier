"""Where a Member is logged in, in Settings: their browsers, and logging out
the others."""

from datetime import datetime

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from songelier.api.auth import CurrentMember, VisitorDep, current_member
from songelier.deps import Db
from songelier.people import sessions

router = APIRouter(prefix="/api/me/logins", dependencies=[Depends(current_member)])


class Login(BaseModel):
    id: str
    device: str  # such as "Safari on iPhone"
    last_used_at: datetime
    here: bool  # this very browser


@router.get("")
def list_logins(visitor: VisitorDep, member: CurrentMember, db: Db) -> list[Login]:
    """Where the Member is logged in: this browser, and then the others."""
    here = sessions.valid_session(db, visitor)
    logins = [
        Login(
            id=sessions.public_id(session),
            device=session.device or "Unknown device",
            last_used_at=sessions.last_used(session),
            here=session is here,
        )
        for session in sessions.sessions_of(db, member)
    ]
    return sorted(logins, key=lambda login: not login.here)


@router.post("/log-out-others", status_code=status.HTTP_204_NO_CONTENT)
def log_out_others(visitor: VisitorDep, member: CurrentMember, db: Db) -> Response:
    """Log the Member out everywhere but here. Their phone apps stay."""
    sessions.log_out_elsewhere(db, member, visitor)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{login_id}", status_code=status.HTTP_204_NO_CONTENT)
def log_out_one(login_id: str, member: CurrentMember, db: Db) -> Response:
    """Log out one of the Member's browsers, at once."""
    sessions.log_out_one(db, member, login_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
