"""What new passwords must be like, wherever they are chosen."""

import pytest
from argon2 import PasswordHasher
from conftest import BASE_URL, PASSWORD, AddMember, log_in, make_link, use_link
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from songelier.cli import app
from songelier.people.passwords import PasswordError, check_password
from songelier.settings import Settings
from songelier.storage.models import Member

COMMON = "Many people use that password."
GUESSED = "That password is easy to guess."


@pytest.mark.parametrize(
    ("password", "why"),
    [
        ("ninechars", "at least 10 characters"),
        ("x" * 201, "up to 200 characters"),
        ("1234567890", COMMON),
        ("QWERTYuiop", COMMON),
        ("Password2026", COMMON),
        ("Summer2026!", COMMON),
        ("football 1", COMMON),
        ("mette.j123456789", GUESSED),
        ("Mette.J!!!", GUESSED),
        ("Songelier1", GUESSED),
    ],
)
def test_easy_ones_are_refused(password: str, why: str) -> None:
    with pytest.raises(PasswordError, match=why):
        check_password(password, "Mette.J")


@pytest.mark.parametrize(
    "password",
    [
        "correct horse battery",
        "blå elefant cykler",
        "x7Kpq2mVzw",
        "x" * 150,
        "summer 48261937",  # more than a year behind it
        "password\nbehind a line",
    ],
)
def test_others_are_not(password: str) -> None:
    check_password(password, "mette")


def test_a_link_takes_no_easy_password_and_still_works_after(
    michael: TestClient,
) -> None:
    link = make_link(michael, "mette")
    device = TestClient(michael.app, base_url=BASE_URL)

    refused = use_link(device, link, "mette12345")

    assert refused.status_code == 400
    assert refused.json()["detail"].startswith(GUESSED)
    assert use_link(device, link).status_code == 200


def test_nor_do_settings(michael: TestClient) -> None:
    for password, why in (("short", "Passwords need"), ("password123", COMMON)):
        body = {"current_password": PASSWORD, "new_password": password}
        refused = michael.put("/api/me/password", json=body)
        assert refused.status_code == 400
        assert refused.json()["detail"].startswith(why)


def test_nor_does_the_command_line(settings_env: Settings) -> None:
    result = CliRunner().invoke(app, ["create-member", "bo", "--password", "password1"])

    assert result.exit_code == 1
    assert "at least 10 characters" in result.output


def test_passwords_from_before_still_work(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("mette")
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(Member).values(password_hash=PasswordHasher().hash("secret")))
        db.commit()

    log_in(client, "mette", "secret")
