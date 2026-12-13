"""The logged-in Member: who they are, their own settings and their password."""

from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from songelier.api.auth import CurrentMember, VisitorDep, current_member
from songelier.deps import Db
from songelier.people import logins
from songelier.people.members import MemberColor, Theme, reset_views, save_preferences
from songelier.storage.models import Member

router = APIRouter(prefix="/api/me", dependencies=[Depends(current_member)])


class MemberOut(BaseModel):
    """The Member, as only they themselves see it."""

    username: str
    admin: bool
    email: str | None
    email_confirmed: bool
    color: MemberColor
    theme: Theme
    preferences: dict[str, Any]


def member_out(member: Member) -> MemberOut:
    return MemberOut.model_validate(member, from_attributes=True)


@router.get("")
def me(member: CurrentMember) -> MemberOut:
    """Who is logged in."""
    return member_out(member)


class SettingsUpdate(BaseModel):
    color: MemberColor | None = None
    theme: Theme | None = None


@router.patch("")
def update_my_settings(
    body: SettingsUpdate, member: CurrentMember, db: Db
) -> MemberOut:
    """Change the logged-in Member's own settings (colour, theme)."""
    if body.color is not None:
        member.color = body.color
    if body.theme is not None:
        member.theme = body.theme
    db.commit()
    return member_out(member)


@router.patch("/preferences")
def update_my_preferences(
    body: dict[str, Any], member: CurrentMember, db: Db
) -> dict[str, Any]:
    """Save some of the logged-in Member's preferences: each top-level key
    given replaces the one saved, and null removes it. Returns them all."""
    save_preferences(member, body)
    db.commit()
    return member.preferences


@router.post("/preferences/reset-views")
def reset_my_views(member: CurrentMember, db: Db) -> dict[str, Any]:
    """Put the logged-in Member's views back to the defaults. Returns the
    preferences left."""
    reset_views(member)
    db.commit()
    return member.preferences


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


@router.put("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_my_password(
    body: PasswordChange, visitor: VisitorDep, member: CurrentMember, db: Db
) -> None:
    """Change the logged-in Member's password. Other devices are logged out,
    and a reset link stops working."""
    logins.change_password(
        db, visitor, member, body.current_password, body.new_password
    )
