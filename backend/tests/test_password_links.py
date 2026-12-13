"""The HTTP API seam: invite and reset links, with which Members choose their
own password."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier

import pytest
from conftest import (
    BASE_URL,
    PASSWORD,
    AddMember,
    log_in,
    make_link,
    other_device,
    use_link,
)
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from songelier.people import password_links
from songelier.people.members import find_member
from songelier.settings import Settings
from songelier.storage.db import create_db_engine, upgrade_schema
from songelier.storage.models import LoginSession, PasswordLink, utcnow

NO_LONGER_WORKS = "This link no longer works. Ask an Admin for a new one."


def browser(client: TestClient) -> TestClient:
    """Another browser, not logged in."""
    return TestClient(client.app, base_url=BASE_URL)


def invite(by: TestClient, username: str = "anna", **options: object) -> dict:
    response = by.post("/api/members", json={"username": username, **options})
    assert response.status_code == 201, response.text
    return response.json()


def open_link(client: TestClient, link: str) -> tuple[int, dict]:
    response = client.post(
        "/api/password-links/open", json={"token": link.partition("#")[2]}
    )
    return response.status_code, response.json()


def row(admin: TestClient, username: str) -> dict:
    listed = admin.get("/api/members").json()["members"]
    return next(m for m in listed if m["username"] == username)


def tries_to_log_in(client: TestClient, username: str, password: str) -> int:
    return (
        browser(client)
        .post("/api/session", json={"username": username, "password": password})
        .status_code
    )


def lasts(expires_at: str) -> timedelta:
    """How long until then, to the nearest hour."""
    left = datetime.fromisoformat(expires_at) - utcnow()
    return timedelta(hours=round(left / timedelta(hours=1)))


def expire_links(client: TestClient) -> None:
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(PasswordLink).values(expires_at=utcnow()))
        db.commit()


def test_a_new_member_joins_with_their_link(michael: TestClient) -> None:
    made = invite(michael, email=" anna@example.com ")

    anna = made["member"]
    assert (anna["username"], anna["admin"], anna["songs"]) == ("anna", False, 0)
    assert anna["email"] == "anna@example.com"
    assert (anna["invited"], anna["can_log_in"]) == (True, False)
    assert anna["link_expires_at"] == made["expires_at"]
    assert lasts(made["expires_at"]) == timedelta(days=7)
    assert made["link"].startswith("/set-password#")

    device = browser(michael)
    # Any number of times: messaging apps open links to show a preview.
    for _ in range(2):
        assert open_link(device, made["link"]) == (
            200,
            {"username": "anna", "invited": True},
        )
    joined = use_link(device, made["link"], "my own secret")

    assert joined.status_code == 200, joined.text
    assert joined.json()["username"] == "anna"
    assert device.get("/api/me").json()["email"] == "anna@example.com"
    log_in(browser(michael), "anna", "my own secret")
    anna = row(michael, "anna")
    assert (anna["invited"], anna["can_log_in"]) == (False, True)
    assert anna["link_expires_at"] is None


def test_an_invited_member_cant_log_in_yet(michael: TestClient) -> None:
    invite(michael)

    # The last is what a login is compared with when there is no password.
    for guess in ("", "None", PASSWORD, "not a real password"):
        assert tries_to_log_in(michael, "anna", guess) == 401


def test_a_link_works_once_and_not_when_replaced_or_expired(
    michael: TestClient,
) -> None:
    used = invite(michael)["link"]
    assert use_link(browser(michael), used).status_code == 200
    replaced = make_link(michael, "mette")
    make_link(michael, "mette")
    expired = invite(michael, "oscar")["link"]
    expire_links(michael)

    for link in (used, replaced, expired, "/set-password#made-up", "/set-password"):
        device = browser(michael)
        assert open_link(device, link) == (404, {"detail": NO_LONGER_WORKS})
        answer = use_link(device, link)
        assert (answer.status_code, answer.json()["detail"]) == (404, NO_LONGER_WORKS)
        assert device.get("/api/me").status_code == 401

    # An expired invitation shows, and is renewed as an invitation.
    oscar = row(michael, "oscar")
    assert oscar["invited"] is True
    again = michael.post(f"/api/members/{oscar['id']}/link", json={}).json()
    assert lasts(again["expires_at"]) == timedelta(days=7)
    assert use_link(browser(michael), again["link"]).status_code == 200


def test_a_refused_password_leaves_the_link_working(michael: TestClient) -> None:
    link = invite(michael)["link"]

    refused = use_link(browser(michael), link, "short")

    assert refused.status_code == 400
    assert "at least 10 characters" in refused.json()["detail"]
    assert use_link(browser(michael), link).status_code == 200


def test_of_two_uses_at_once_one_works(
    michael: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    link = invite(michael)["link"]
    together = Barrier(2, timeout=10)
    hash_password = password_links.hash_password

    def both_past_the_check(password: str, username: str) -> str:
        together.wait()
        return hash_password(password, username)

    monkeypatch.setattr(password_links, "hash_password", both_past_the_check)

    with ThreadPoolExecutor() as pool:
        uses = [
            pool.submit(use_link, browser(michael), link, password)
            for password in ("first secret", "second secret")
        ]
        answers = [use.result().status_code for use in uses]

    assert sorted(answers) == [200, 404]
    logins = [
        tries_to_log_in(michael, "anna", p) for p in ("first secret", "second secret")
    ]
    # Only the password from the one that worked.
    assert logins == [200 if answer == 200 else 401 for answer in answers]


def test_a_reset_changes_nothing_until_it_is_used(michael: TestClient) -> None:
    phone = other_device(michael, "mette")
    link = make_link(michael, "mette")
    assert lasts(row(michael, "mette")["link_expires_at"]) == timedelta(days=1)

    assert phone.get("/api/me").status_code == 200
    log_in(browser(michael), "mette")
    for _ in range(5):  # locked out by now
        tries_to_log_in(michael, "mette", "a wrong guess")
    assert tries_to_log_in(michael, "mette", PASSWORD) == 429

    device = browser(michael)
    assert open_link(device, link)[1] == {"username": "mette", "invited": False}
    assert use_link(device, link, "my new secret").status_code == 200

    assert device.get("/api/me").status_code == 200
    assert phone.get("/api/me").status_code == 401
    assert tries_to_log_in(michael, "mette", PASSWORD) == 401
    log_in(browser(michael), "mette", "my new secret")


def test_a_reset_can_log_them_out_at_once(michael: TestClient) -> None:
    phone = other_device(michael, "mette")

    link = make_link(michael, "mette", log_out=True)

    assert phone.get("/api/me").status_code == 401
    assert tries_to_log_in(michael, "mette", PASSWORD) == 401
    mette = row(michael, "mette")
    assert (mette["invited"], mette["can_log_in"]) == (False, False)
    assert use_link(browser(michael), link).status_code == 200


def test_changing_your_own_password_cancels_a_reset(michael: TestClient) -> None:
    link = make_link(michael, "mette")
    mette = other_device(michael, "mette")

    mette.put(
        "/api/me/password",
        json={"current_password": PASSWORD, "new_password": "my own choice"},
    )

    assert open_link(browser(michael), link)[0] == 404


def test_removing_a_member_cancels_their_link(michael: TestClient) -> None:
    made = invite(michael)

    assert michael.delete(f"/api/members/{made['member']['id']}").status_code == 204

    assert open_link(browser(michael), made["link"])[0] == 404


def test_an_admin_makes_no_link_for_themselves(michael: TestClient) -> None:
    """It would do without the current password."""
    me = row(michael, "michael")["id"]

    link = michael.post(f"/api/members/{me}/link", json={})
    email = michael.patch(f"/api/members/{me}", json={"email": "m@example.com"})

    assert link.status_code == email.status_code == 400
    assert link.json()["detail"] == "You change your own password in Settings."
    assert email.json()["detail"] == "You change your own email address in Settings."


def test_an_admin_who_cant_log_in_is_not_the_one_there_must_be(
    michael: TestClient,
) -> None:
    link = invite(michael, admin=True)["link"]
    me = row(michael, "michael")["id"]

    refused = michael.patch(f"/api/members/{me}", json={"admin": False})
    assert refused.status_code == 400
    assert refused.json()["detail"] == "There must always be at least one Admin."

    use_link(browser(michael), link)
    given_up = michael.patch(f"/api/members/{me}", json={"admin": False})
    assert given_up.status_code == 200


def test_only_a_hash_of_the_link_is_stored(
    michael: TestClient, settings: Settings
) -> None:
    token = invite(michael)["link"].partition("#")[2]

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
        assert db.scalar(select(PasswordLink.token_hash)) != token
    assert token.encode() not in Path(settings.database_path).read_bytes()


def test_members_change_their_own_email_with_their_password(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("michael", email="old@example.com")
    log_in(client, "michael")

    def change(email: str | None, password: str = PASSWORD) -> tuple[int, dict]:
        answer = client.put(
            "/api/me/email", json={"current_password": password, "email": email}
        )
        return answer.status_code, answer.json()

    assert change("new@example.com", "a wrong one") == (
        400,
        {"detail": "Current password is wrong."},
    )
    for bad in ("new", "a b@example.com", "a@example.com\r\nBcc: b@example.com"):
        assert change(bad) == (400, {"detail": "That isn't an email address."})
    assert change("x" * 250 + "@example.com")[0] == 400
    assert client.get("/api/me").json()["email"] == "old@example.com"

    assert change("new@example.com")[1]["email"] == "new@example.com"
    assert change("")[1]["email"] is None


def test_admins_change_a_members_email(michael: TestClient) -> None:
    mette = row(michael, "mette")["id"]
    url = f"/api/members/{mette}"

    # Two Members may share an address.
    invite(michael, email="us@example.com")
    changed = michael.patch(url, json={"email": "us@example.com"})
    assert changed.json()["email"] == "us@example.com"
    assert michael.patch(url, json={"email": "nonsense"}).status_code == 400

    # Changing something else leaves it.
    assert michael.patch(url, json={"admin": True}).json()["email"] == "us@example.com"
    assert michael.patch(url, json={"email": None}).json()["email"] is None


def test_the_schema_migration_keeps_members_and_their_sessions(
    tmp_path: Path,
) -> None:
    engine = create_db_engine(Settings(database_path=tmp_path / "db.sqlite"))
    upgrade_schema(engine, "0012")
    with engine.begin() as db:
        db.execute(
            text(
                "INSERT INTO members (id, username, password_hash, admin, color,"
                " theme, created_at) VALUES (1, 'Michael', 'x', 1, 'teal', 'system',"
                " '2026-01-01 00:00:00')"
            )
        )
        db.execute(
            text(
                "INSERT INTO sessions VALUES"
                " ('abc', 1, '2026-01-01 00:00:00', '2027-01-01 00:00:00')"
            )
        )

    upgrade_schema(engine)

    with Session(engine) as db:
        assert db.get(LoginSession, "abc") is not None
        # Usernames still ignore case.
        michael = find_member(db, "MICHAEL")
        assert michael is not None
        assert (michael.password_hash, michael.email) == ("x", None)
