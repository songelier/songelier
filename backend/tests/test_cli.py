"""The CLI seam."""

import sqlite3

from conftest import PASSWORD, SCHEMA_HEAD, log_in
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
        app, ["create-member", username, *options], input=f"{password}\n{password}\n"
    )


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
    assert "at least 8 characters" in short_password.output
    assert bad_name.exit_code == 1
    assert "Usernames are" in bad_name.output
