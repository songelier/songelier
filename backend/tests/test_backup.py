"""The CLI seam, and the nightly schedule: backups of the database (ADR-0004).

A backup is a consistent snapshot taken with SQLite's backup API while the
app runs, kept in the backup folder (the NAS in production).
"""

import dataclasses
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

from conftest import BASE_URL, AddMember
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from songelier.app import create_app
from songelier.cli import app
from songelier.settings import Settings
from songelier.storage.backup import backup_due, next_backup, take_backup

runner = CliRunner()


def backups(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


def test_a_backup_taken_while_the_app_runs_opens_with_the_data(
    settings_env: Settings, client: TestClient, add_member: AddMember
) -> None:
    add_member("michael")

    result = runner.invoke(app, ["backup"])

    assert result.exit_code == 0, result.output
    [name] = backups(settings_env.backup_dir)
    assert name.startswith("songelier-") and name.endswith(".db")
    assert f"Backed up the database to {settings_env.backup_dir / name}" in (
        result.output
    )
    # One self-contained file: no write-ahead log beside it.
    with sqlite3.connect(settings_env.backup_dir / name) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert db.execute("SELECT username FROM members").fetchall() == [("michael",)]


def test_only_the_newest_backups_are_kept(
    settings: Settings, client: TestClient
) -> None:
    start = datetime(2026, 12, 1, 3, 30)
    for day in range(5):
        take_backup(settings, keep=3, now=start + timedelta(days=day))
    # Left behind by a copy that was cut off.
    (settings.backup_dir / "songelier-2026-11-30_033000.db.partial").touch()
    take_backup(settings, keep=3, now=start + timedelta(days=5))

    assert backups(settings.backup_dir) == [
        "songelier-2026-12-04_033000.db",
        "songelier-2026-12-05_033000.db",
        "songelier-2026-12-06_033000.db",
    ]


def test_the_number_kept_comes_from_the_environment(
    settings_env: Settings, client: TestClient, monkeypatch
) -> None:
    monkeypatch.setenv("SONGELIER_BACKUP_KEEP", "1")

    assert runner.invoke(app, ["backup"]).exit_code == 0
    assert runner.invoke(app, ["backup"]).exit_code == 0

    assert len(backups(settings_env.backup_dir)) == 1


def test_backups_run_at_half_past_three_and_catch_up_after_downtime() -> None:
    evening = datetime(2026, 12, 11, 22, 0)
    night = datetime(2026, 12, 12, 3, 0)

    assert next_backup(evening) == datetime(2026, 12, 12, 3, 30)
    assert next_backup(night) == datetime(2026, 12, 12, 3, 30)
    assert next_backup(datetime(2026, 12, 12, 3, 30)) == datetime(2026, 12, 13, 3, 30)
    # At startup: one is due if the newest is over a day old, or there is none.
    assert backup_due(None, evening)
    assert backup_due(evening - timedelta(hours=25), evening)
    assert not backup_due(evening - timedelta(hours=20), evening)


def test_the_app_catches_up_on_a_missed_nightly_backup_when_it_starts(
    settings: Settings,
) -> None:
    nightly = dataclasses.replace(settings, nightly_backup=True)

    with TestClient(create_app(nightly), base_url=BASE_URL):
        for _ in range(50):
            if backups(settings.backup_dir):
                break
            time.sleep(0.1)

    [name] = backups(settings.backup_dir)
    assert name.startswith("songelier-")
