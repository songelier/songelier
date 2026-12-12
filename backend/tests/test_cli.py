"""The CLI seam."""

import sqlite3

import pytest
from conftest import PASSWORD, SCHEMA_HEAD, log_in, use_link
from fastapi.testclient import TestClient
from typer.testing import CliRunner, Result

from songelier.cli import app
from songelier.settings import Settings

runner = CliRunner()


def test_schema_upgrade_creates_an_up_to_date_database(settings_env: Settings) -> None:
    result = runner.invoke(app, ["schema-upgrade"])

    assert result.exit_code == 0, result.output
    assert "up to date" in result.output
    with sqlite3.connect(settings_env.database_path) as db:
        version = db.execute("SELECT version_num FROM alembic_version").fetchone()
    assert version == (SCHEMA_HEAD,)


def test_schema_upgrade_is_idempotent(settings_env: Settings) -> None:
    assert runner.invoke(app, ["schema-upgrade"]).exit_code == 0
    assert runner.invoke(app, ["schema-upgrade"]).exit_code == 0


def create(username: str, *options: str, password: str = PASSWORD) -> Result:
    return runner.invoke(
        app, ["create-member", username, "--password", password, *options]
    )


def printed_link(result: Result) -> str:
    """The line with the link, which is all a terminal needs to copy."""
    assert result.exit_code == 0, result.output
    (link,) = [line for line in result.output.splitlines() if "/set-password#" in line]
    return link


def test_create_member_prints_an_invite_link(
    settings_env: Settings, client: TestClient
) -> None:
    result = runner.invoke(
        app, ["create-member", "Michael", "--email", "michael@example.com"]
    )

    assert "Michael, an Admin" in result.output
    assert "Put your instance's address in front" in result.output
    link = printed_link(result)
    assert link.startswith("/set-password#")
    joined = use_link(client, link)
    assert joined.status_code == 200, joined.text
    assert (joined.json()["admin"], joined.json()["email"]) == (
        True,
        "michael@example.com",
    )


def test_links_are_whole_when_the_address_is_set(
    settings_env: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SONGELIER_PUBLIC_ADDRESS", "https://music.example.com/")

    result = runner.invoke(app, ["create-member", "Michael"])

    assert printed_link(result).startswith("https://music.example.com/set-password#")
    assert "in front" not in result.output


def test_reset_password_lets_a_locked_out_admin_back_in(
    settings_env: Settings, client: TestClient
) -> None:
    create("Michael")

    result = runner.invoke(app, ["reset-password", "michael"])

    log_in(client, "Michael")  # nothing changes until the link is used
    assert use_link(client, printed_link(result), "a new secret").status_code == 200
    log_in(client, "Michael", "a new secret")


def test_reset_password_needs_a_member(settings_env: Settings) -> None:
    result = runner.invoke(app, ["reset-password", "nobody"])

    assert result.exit_code == 1
    assert "There is no Member called nobody." in result.output


def test_create_member_needs_an_address_when_the_app_sends_mail(
    settings_env: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without one they couldn't log in: the codes are mailed there."""
    monkeypatch.setenv("SONGELIER_SMTP_HOST", "mail.example.com")
    monkeypatch.setenv("SONGELIER_MAIL_FROM", "music@example.com")
    monkeypatch.setenv("SONGELIER_PUBLIC_ADDRESS", "https://music.example.com")

    refused = runner.invoke(app, ["create-member", "Anna"])
    made = runner.invoke(app, ["create-member", "Anna", "--email", "a@example.com"])

    assert refused.exit_code == 1
    assert "An email address is needed" in refused.output
    assert made.exit_code == 0, made.output


def test_create_member_makes_the_first_member_an_admin(
    settings_env: Settings, client: TestClient
) -> None:
    first = create("Michael")
    second = create("Mette")

    assert first.exit_code == 0, first.output
    assert "Michael, an Admin, colour cobalt" in first.output
    assert "Mette, a Member, colour teal" in second.output
    log_in(client, "michael")
    assert client.get("/api/me").json()["admin"] is True


def test_create_member_with_the_admin_option_and_a_colour(
    settings_env: Settings,
) -> None:
    create("Michael")

    result = create("Mette", "--admin", "--color", "rose")

    assert "Mette, an Admin, colour rose" in result.output


def test_create_member_refuses_duplicates_and_bad_input(
    settings_env: Settings,
) -> None:
    create("Michael")

    duplicate = create("MICHAEL")
    short_password = create("Mette", password="short")
    bad_name = create("Mette Wulff")

    assert duplicate.exit_code == 1
    assert "already exists" in duplicate.output
    assert short_password.exit_code == 1
    assert "at least 10 characters" in short_password.output
    assert bad_name.exit_code == 1
    assert "Usernames are" in bad_name.output
