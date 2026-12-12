"""The HTTP API seam: health, startup and serving the SPA."""

import sqlite3
from pathlib import Path

from conftest import SCHEMA_HEAD
from fastapi.testclient import TestClient

from songelier.app import create_app
from songelier.settings import Settings


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_startup_applies_schema_migrations_in_wal_mode(
    client: TestClient, settings: Settings
) -> None:
    with sqlite3.connect(settings.database_path) as db:
        version = db.execute("SELECT version_num FROM alembic_version").fetchone()
        journal_mode = db.execute("PRAGMA journal_mode").fetchone()

    assert version == (SCHEMA_HEAD,)
    assert journal_mode == ("wal",)


def test_startup_creates_the_storage_folders(
    client: TestClient, settings: Settings
) -> None:
    assert settings.music_root.is_dir()
    assert settings.transcode_cache.is_dir()
    assert settings.backup_dir.is_dir()


def test_unknown_api_path_is_404(client: TestClient) -> None:
    assert client.get("/api/nope").status_code == 404


def spa_client(settings: Settings, tmp_path: Path) -> TestClient:
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<div id=app></div>")
    (static / "assets" / "app.js").write_text("console.log('hi')")
    (tmp_path / "secret.txt").write_text("not for the browser")
    return TestClient(create_app(Settings(**{**vars(settings), "static_dir": static})))


def test_spa_serves_built_files(settings: Settings, tmp_path: Path) -> None:
    with spa_client(settings, tmp_path) as client:
        response = client.get("/assets/app.js")

    assert response.status_code == 200
    assert "console.log" in response.text


def test_spa_routes_fall_back_to_index(settings: Settings, tmp_path: Path) -> None:
    with spa_client(settings, tmp_path) as client:
        for path in ("/", "/library", "/collection/albums"):
            response = client.get(path)
            assert response.status_code == 200
            assert response.text == "<div id=app></div>"


def test_spa_keeps_api_404s_and_files_outside_static(
    settings: Settings, tmp_path: Path
) -> None:
    with spa_client(settings, tmp_path) as client:
        assert client.get("/api/nope").status_code == 404
        response = client.get("/..%2Fsecret.txt")

    assert "not for the browser" not in response.text
