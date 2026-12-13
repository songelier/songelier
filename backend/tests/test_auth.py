"""The HTTP API seam: logging in, sessions and settings."""

import sqlite3
from datetime import datetime, timedelta

import pytest
from conftest import BASE_URL, PASSWORD, AddMember, log_in
from fastapi.testclient import TestClient

from songelier.people import members, passwords
from songelier.settings import Settings
from songelier.storage.models import utcnow


def session_cookie(response_or_client) -> str:  # noqa: ANN001
    return response_or_client.cookies["__Host-session"]


def test_logging_in_returns_the_member_and_sets_a_safe_cookie(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael", color="teal")

    response = client.post(
        "/api/session", json={"username": "michael", "password": PASSWORD}
    )

    assert response.status_code == 200
    assert response.json() == {
        "username": "Michael",
        "admin": True,
        "email": None,
        "email_confirmed": False,
        "color": "teal",
        "theme": "system",
        "preferences": {},
    }
    cookie = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=lax", "max-age=7776000"):
        assert attribute in cookie


def test_the_current_member_needs_a_session(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael")
    assert client.get("/api/me").status_code == 401

    log_in(client, "Michael")

    assert client.get("/api/me").json()["username"] == "Michael"


def test_every_api_route_except_login_and_health_needs_a_session(
    client: TestClient,
) -> None:
    public = {
        ("POST", "/api/session"),
        ("DELETE", "/api/session"),
        ("POST", "/api/session/code"),
        ("GET", "/api/health"),
        # The link is what lets someone in.
        ("POST", "/api/password-links/open"),
        ("POST", "/api/password-links/use"),
        ("POST", "/api/password-links/request"),
        ("GET", "/api/features"),
    }
    checked = 0
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    for path, operations in paths.items():
        for method in operations:
            if (method.upper(), path) in public:
                continue
            response = client.request(method.upper(), path)
            assert response.status_code == 401, (method, path)
            checked += 1
    assert checked >= 6


def test_wrong_password_and_unknown_username_look_the_same(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael")

    wrong_password = client.post(
        "/api/session", json={"username": "Michael", "password": "nope nope"}
    )
    unknown = client.post(
        "/api/session", json={"username": "nobody", "password": PASSWORD}
    )

    assert wrong_password.status_code == unknown.status_code == 401
    assert wrong_password.json() == unknown.json()
    assert "__Host-session" not in client.cookies


def test_an_unknown_username_takes_as_long(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Checking a password is what takes time, so one is checked either way."""
    checked: list[str | None] = []

    def verify(password_hash: str | None, password: str) -> bool:
        checked.append(password_hash)
        return passwords.verify(password_hash, password)

    monkeypatch.setattr(members, "verify", verify)

    client.post("/api/session", json={"username": "nobody", "password": PASSWORD})

    assert checked == [None]


def test_passwords_are_stored_as_argon2_hashes(
    client: TestClient, add_member: AddMember, settings: Settings
) -> None:
    add_member("Michael")

    with sqlite3.connect(settings.database_path) as db:
        (stored,) = db.execute("SELECT password_hash FROM members").fetchone()

    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_logging_out_ends_the_session_on_the_server(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael")
    log_in(client, "Michael")
    token = session_cookie(client)

    assert client.delete("/api/session").status_code == 204

    assert "__Host-session" not in client.cookies
    stolen = client.get("/api/me", headers={"Cookie": f"__Host-session={token}"})
    assert stolen.status_code == 401


def set_expiry(settings: Settings, expires_at: datetime) -> None:
    with sqlite3.connect(settings.database_path) as db:
        db.execute("UPDATE sessions SET expires_at = ?", (expires_at.isoformat(" "),))


def stored_expiry(settings: Settings) -> datetime:
    with sqlite3.connect(settings.database_path) as db:
        (value,) = db.execute("SELECT expires_at FROM sessions").fetchone()
    return datetime.fromisoformat(value)


def test_expired_sessions_are_rejected(
    client: TestClient, add_member: AddMember, settings: Settings
) -> None:
    add_member("Michael")
    log_in(client, "Michael")

    set_expiry(settings, utcnow() - timedelta(days=400))

    assert client.get("/api/me").status_code == 401


def test_using_a_session_extends_it(
    client: TestClient, add_member: AddMember, settings: Settings
) -> None:
    add_member("Michael")
    log_in(client, "Michael")
    soon = utcnow() + timedelta(days=10)
    set_expiry(settings, soon)

    response = client.get("/api/me")

    assert response.status_code == 200
    assert stored_expiry(settings) > soon + timedelta(days=60)
    assert "max-age=7776000" in response.headers["set-cookie"].lower()


def test_a_member_changes_their_own_settings(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael")
    log_in(client, "Michael")

    response = client.patch("/api/me", json={"theme": "dark", "color": "plum"})

    assert response.status_code == 200
    assert client.get("/api/me").json() | {"username": None} == {
        "username": None,
        "admin": True,
        "email": None,
        "email_confirmed": False,
        "color": "plum",
        "theme": "dark",
        "preferences": {},
    }
    assert client.patch("/api/me", json={"theme": "sepia"}).status_code == 422
    assert client.patch("/api/me", json={"color": "beige"}).status_code == 422


def test_changing_password_needs_the_current_one(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael")
    log_in(client, "Michael")

    wrong = client.put(
        "/api/me/password",
        json={"current_password": "not it at all", "new_password": "a new secret"},
    )
    too_short = client.put(
        "/api/me/password",
        json={"current_password": PASSWORD, "new_password": "short"},
    )

    assert wrong.status_code == 400
    assert too_short.status_code == 400
    log_in(client, "Michael")  # the old password still works


def test_changing_password_logs_out_other_devices(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("Michael")
    other_device = TestClient(client.app, base_url=BASE_URL)
    log_in(other_device, "Michael")
    log_in(client, "Michael")

    response = client.put(
        "/api/me/password",
        json={"current_password": PASSWORD, "new_password": "a new secret"},
    )

    assert response.status_code == 204
    assert client.get("/api/me").status_code == 200
    assert other_device.get("/api/me").status_code == 401
    old = client.post(
        "/api/session", json={"username": "Michael", "password": PASSWORD}
    )
    assert old.status_code == 401
    log_in(client, "Michael", "a new secret")
