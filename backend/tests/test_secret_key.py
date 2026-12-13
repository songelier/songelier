"""API keys in the database are no use without the secret key in the settings."""

import hashlib
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import BASE_URL, PASSWORD, log_in
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from subsonic_schema import call, failure, make_key

from songelier.app import create_app
from songelier.people.members import create_member
from songelier.settings import Settings, SettingsError
from songelier.storage.backup import take_backup
from songelier.storage.db import create_db_engine, upgrade_schema

OLD_KEY = "an-api-key-from-before-they-were-encrypted"
OFF = "Phone apps are turned off on this Songelier."

Run = Callable[..., TestClient]


@contextmanager
def running(settings: Settings, secret_key: str | None) -> Iterator[TestClient]:
    """The app on the same data, with this secret key, and anna logged in."""
    app = create_app(replace(settings, secret_key=secret_key))
    with TestClient(app, base_url=BASE_URL) as client:
        log_in(client, "anna")
        yield client


@pytest.fixture
def anna(settings: Settings) -> None:
    """A Member, in a database that is up to date."""
    with prepared(settings) as db:
        create_member(db, "anna", PASSWORD)
        db.commit()


@contextmanager
def prepared(settings: Settings) -> Iterator[Session]:
    settings.ensure_dirs()
    engine = create_db_engine(settings)
    upgrade_schema(engine)
    with Session(engine) as db:
        yield db
    engine.dispose()


def everything_in(folder: Path) -> bytes:
    """All the files: the database, what SQLite keeps beside it, and backups."""
    return b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file())


ONE, OTHER = "one secret key for the API keys!", "another secret key for the keys!"


def test_neither_the_database_nor_a_backup_holds_the_key(
    settings: Settings, anna: None
) -> None:
    with running(settings, ONE) as client:
        key = make_key(client)
        assert call(client, "ping", apiKey=key)["status"] == "ok"
        take_backup(settings)
        assert key.encode() not in everything_in(settings.database_path.parent)

    stored = everything_in(settings.backup_dir)
    assert len(stored) > 10_000
    for secret in (key, hashlib.sha256(key.encode()).hexdigest(), ONE):
        assert secret.encode() not in stored


def test_with_another_secret_key_the_keys_stop_working(
    settings: Settings, anna: None, caplog: pytest.LogCaptureFixture
) -> None:
    with running(settings, ONE) as client:
        old = make_key(client, "Old phone")

    with running(settings, OTHER) as client:
        assert "(made with another one): 1" in caplog.text
        assert failure(client, "ping", apiKey=old)["code"] == 44
        assert failure(client, "ping", u="anna", p=old)["code"] == 40
        new = make_key(client, "New phone")
        assert call(client, "ping", u="anna", p=new)["status"] == "ok"
        listed = client.get("/api/me/api-keys").json()
        assert [(k["name"], k["works"]) for k in listed] == [
            ("New phone", True),
            ("Old phone", False),
        ]

    with running(settings, ONE) as client:
        assert call(client, "ping", apiKey=old)["status"] == "ok"


def test_without_a_secret_key_phone_apps_are_off(
    settings: Settings, anna: None, caplog: pytest.LogCaptureFixture
) -> None:
    with running(settings, ONE) as client:
        assert client.get("/api/features").json()["phone_apps"] is True
        key = make_key(client)

    with running(settings, None) as client:
        assert "(it isn't set): 1" in caplog.text
        assert client.get("/api/features").json()["phone_apps"] is False
        refused = client.post("/api/me/api-keys", json={"name": "Phone"})
        assert (refused.status_code, refused.json()["detail"]) == (400, OFF)
        for login in ({"apiKey": key}, {"u": "anna", "p": key}):
            assert failure(client, "ping", **login)["message"] == OFF
        # It can still be revoked.
        (listed,) = client.get("/api/me/api-keys").json()
        assert listed["works"] is False
        revoked = client.delete(f"/api/me/api-keys/{listed['id']}")
        assert revoked.status_code == 204


def test_keys_from_before_are_encrypted_at_the_start_and_keep_working(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    settings.ensure_dirs()
    engine = create_db_engine(settings)
    upgrade_schema(engine, "0016")
    with Session(engine) as db:
        create_member(db, "anna", PASSWORD)
        db.commit()
    engine.dispose()
    with sqlite3.connect(settings.database_path) as db:
        db.execute(
            "INSERT INTO api_keys (member_id, name, key, created_at)"
            " VALUES (1, 'Phone', ?, '2026-01-01 00:00:00')",
            (OLD_KEY,),
        )
    db.close()

    # Not without the secret key, but nothing is lost either.
    with running(settings, None) as client:
        assert failure(client, "ping", apiKey=OLD_KEY)["message"] == OFF

    with running(settings, ONE) as client:
        assert "Encrypted the API keys: 1. Backups from before" in caplog.text
        assert OLD_KEY not in caplog.text
        assert call(client, "ping", apiKey=OLD_KEY)["status"] == "ok"
        assert call(client, "ping", u="anna", p=OLD_KEY)["status"] == "ok"
        # Nor in space that SQLite freed and would use again later.
        data = settings.database_path.parent
        assert OLD_KEY.encode() not in everything_in(data)

    caplog.clear()
    with running(settings, ONE) as client:
        assert "API keys" not in caplog.text
        assert call(client, "ping", apiKey=OLD_KEY)["status"] == "ok"


def test_the_secret_key_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for nothing in ("", "  "):
        monkeypatch.setenv("SONGELIER_SECRET_KEY", nothing)
        assert Settings.from_env().secret_key is None

    monkeypatch.setenv("SONGELIER_SECRET_KEY", f" {ONE}\n")
    settings = Settings.from_env()
    assert settings.secret_key == ONE
    assert ONE not in repr(settings)

    monkeypatch.setenv("SONGELIER_SECRET_KEY", "too short")
    with pytest.raises(SettingsError, match="openssl rand") as error:
        Settings.from_env()
    assert "too short" not in str(error.value)
