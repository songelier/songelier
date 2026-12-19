"""The HTTP API seam: Admins managing the family's Members."""

from datetime import timedelta

from conftest import (
    WALK_OF_LIFE,
    AddMember,
    AudioFactory,
    add_all,
    files_under,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from songelier.settings import Settings
from songelier.storage.models import Job, LoginSession, Member, utcnow


def members(client: TestClient) -> dict[str, dict]:
    response = client.get("/api/members")
    assert response.status_code == 200, response.text
    return {m["username"]: m for m in response.json()["members"]}


def member_id(client: TestClient, username: str) -> int:
    return members(client)[username]["id"]


def test_an_admin_sees_every_member_with_what_they_hold(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)
    upload(miles, make_audio("mp3", **{**WALK_OF_LIFE, "title": "Ride"}))
    miles.post("/api/playlists", json={"name": "Mix"})

    listed = members(miles)

    assert sorted(listed) == ["maud", "miles"]
    me = listed["miles"]
    assert {k: me[k] for k in ("admin", "songs", "playlists", "imported", "inbox")} == {
        "admin": True,
        "songs": 1,
        "playlists": 1,
        "imported": 1,
        "inbox": 1,
    }
    assert me["color"] == "cobalt"
    assert me["last_seen_at"] is not None  # logged in just now
    assert listed["maud"]["last_seen_at"] is None  # never
    assert listed["maud"]["admin"] is False


def test_using_the_app_is_noted_as_last_seen(
    miles: TestClient, add_member: AddMember
) -> None:
    add_member("anna")
    engine = miles.app.state.engine  # type: ignore[attr-defined]
    anna = other_device(miles, "anna")
    seen = members(miles)["anna"]["last_seen_at"]
    assert seen is not None

    # Pretend the last visit was a day ago: the next request notes a new one.
    with Session(engine) as db:
        db.execute(
            update(Member)
            .where(Member.username == "anna")
            .values(last_seen_at=utcnow() - timedelta(days=1))
        )
        db.execute(
            update(LoginSession).values(last_used_at=utcnow() - timedelta(days=1))
        )
        db.commit()
    anna.get("/api/me")

    assert members(miles)["anna"]["last_seen_at"] > seen


def test_adding_a_member_checks_name_and_email(miles: TestClient) -> None:
    for body, detail in (
        ({"username": "Maud"}, "A Member called Maud already exists."),
        (
            {"username": "two words"},
            "Usernames are 1 to 40 letters, digits, dots, dashes or underscores.",
        ),
        ({"username": "anna", "email": "anna"}, "That isn't an email address."),
    ):
        response = miles.post("/api/members", json=body)
        assert response.status_code == 400, body
        assert response.json()["detail"] == detail
    assert "anna" not in members(miles)


def test_admin_is_granted_and_revoked_but_never_from_the_last_admin(
    miles: TestClient,
) -> None:
    maud_id = member_id(miles, "maud")
    miles_id = member_id(miles, "miles")

    granted = miles.patch(f"/api/members/{maud_id}", json={"admin": True})
    assert granted.status_code == 200, granted.text
    assert granted.json()["admin"] is True

    # With two Admins, either may give it up, even their own.
    assert (
        miles.patch(f"/api/members/{miles_id}", json={"admin": False}).status_code
        == 200
    )
    maud = other_device(miles, "maud")
    refused = maud.patch(f"/api/members/{maud_id}", json={"admin": False})
    assert refused.status_code == 400
    assert refused.json()["detail"] == "There must always be at least one Admin."
    assert members(maud)["maud"]["admin"] is True


def test_nobody_removes_themselves(miles: TestClient) -> None:
    response = miles.delete(f"/api/members/{member_id(miles, 'miles')}")

    assert response.status_code == 400
    assert response.json()["detail"] == "You can't remove yourself. Another Admin can."


def test_removing_a_member_removes_their_own_things_but_not_their_music(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    maud = other_device(miles, "maud")
    upload(maud, make_audio("mp3", **WALK_OF_LIFE))
    add_all(maud)
    upload(maud, make_audio("mp3", **{**WALK_OF_LIFE, "title": "Ride"}))
    (walk,) = [t["id"] for t in library(maud)["tracks"]]
    maud.post("/api/playlists", json={"name": "Hers", "track_ids": [walk]})
    maud.patch(f"/api/library/{walk}", json={"rating": 5})
    music_before = files_under(settings.music_root)

    response = miles.delete(f"/api/members/{member_id(miles, 'maud')}")

    assert response.status_code == 204, response.text
    assert "maud" not in members(miles)
    # Logged out everywhere.
    assert maud.get("/api/me").status_code == 401
    # The music they imported stays, its importer now unknown.
    (song,) = miles.get("/api/collection").json()["tracks"]
    assert (song["title"], song["imported_by"]) == ("Walk of Life", None)
    assert files_under(settings.music_root) == music_before
    # What waited in their Inbox is gone, files and all.
    assert files_under(settings.inbox_dir) == []
    engine = miles.app.state.engine  # type: ignore[attr-defined]
    with Session(engine) as db:
        assert db.scalar(select(Member).where(Member.username == "maud")) is None


def test_a_member_with_work_in_progress_is_not_removed(miles: TestClient) -> None:
    maud_id = member_id(miles, "maud")
    engine = miles.app.state.engine  # type: ignore[attr-defined]
    with Session(engine) as db:
        db.add(Job(kind="import", member_id=maud_id, payload={}, status="running"))
        db.commit()

    response = miles.delete(f"/api/members/{maud_id}")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "maud has work in progress, such as an Import. Try again when it's done."
    )


def test_only_admins_manage_members(miles: TestClient) -> None:
    maud = other_device(miles, "maud")
    miles_id = member_id(miles, "miles")

    for response in (
        maud.get("/api/members"),
        maud.post("/api/members", json={"username": "anna"}),
        maud.patch(f"/api/members/{miles_id}", json={"admin": False}),
        maud.post(f"/api/members/{miles_id}/link", json={}),
        maud.delete(f"/api/members/{miles_id}"),
    ):
        assert response.status_code == 403
        assert response.json()["detail"] == "Only Admins can manage Members."


def test_unknown_members_are_404(miles: TestClient) -> None:
    for response in (
        miles.patch("/api/members/999", json={"admin": True}),
        miles.post("/api/members/999/link", json={}),
        miles.delete("/api/members/999"),
    ):
        assert response.status_code == 404
        assert response.json()["detail"] == "No such Member."
