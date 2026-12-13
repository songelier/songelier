"""Shared fixtures for the API and CLI test seams."""

import base64
import shutil
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import mutagen
import pytest
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from httpx2 import Response
from mutagen.flac import Picture
from mutagen.id3 import APIC
from mutagen.mp4 import MP4Cover
from sqlalchemy.orm import Session

from songelier.app import create_app
from songelier.people.members import create_member
from songelier.settings import ENV_PREFIX, MailSettings, Settings
from songelier.storage.db import SCHEMA_MIGRATIONS_DIR

# The newest schema migration, which startup and schema-upgrade must reach.
SCHEMA_HEAD = ScriptDirectory(str(SCHEMA_MIGRATIONS_DIR)).get_current_head()
# Login cookies are Secure, so the test client talks HTTPS.
BASE_URL = "https://testserver"
PASSWORD = "correct horse battery"

# A mail server, for instances that send mail.
MAIL_ADDRESS = "https://music.example.com"
MAIL = MailSettings(
    host="mail.example.com",
    sender="Songelier <music@example.com>",
    username="music",
    password="smtp-secret",
)

# ffmpeg codec and container for each format tests can ask for.
AUDIO_FORMATS = {
    "mp3": ("libmp3lame", "mp3"),
    "aac": ("aac", "m4a"),
    "alac": ("alac", "m4a"),
    "flac": ("flac", "flac"),
}

AudioFactory = Callable[..., Path]
AddMember = Callable[..., None]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Settings pointing at temporary folders and a temporary database."""
    return Settings(
        music_root=tmp_path / "music",
        inbox_dir=tmp_path / "inbox",
        database_path=tmp_path / "data" / "songelier.db",
        transcode_cache=tmp_path / "transcode-cache",
        backup_dir=tmp_path / "backups",
        secret_key="a secret key for the tests alone",
        run_jobs_inline=True,
        nightly_backup=False,
    )


@pytest.fixture
def settings_env(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Settings:
    """The same settings, exported as environment variables for the CLI."""
    monkeypatch.setenv(ENV_PREFIX + "MUSIC_ROOT", str(settings.music_root))
    monkeypatch.setenv(ENV_PREFIX + "INBOX_DIR", str(settings.inbox_dir))
    monkeypatch.setenv(ENV_PREFIX + "DATABASE_PATH", str(settings.database_path))
    monkeypatch.setenv(ENV_PREFIX + "TRANSCODE_CACHE", str(settings.transcode_cache))
    monkeypatch.setenv(ENV_PREFIX + "BACKUP_DIR", str(settings.backup_dir))
    return settings


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """The app in-process, with startup (schema migrations) run."""
    with TestClient(create_app(settings), base_url=BASE_URL) as test_client:
        yield test_client


@pytest.fixture
def add_member(client: TestClient) -> AddMember:
    """Create a Member directly in the app's database.

    Usage: ``add_member("mette", admin=True)``; the password is ``PASSWORD``.
    """

    def add(username: str, password: str = PASSWORD, **options: object) -> None:
        with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
            create_member(db, username, password, **options)  # type: ignore[arg-type]
            db.commit()

    return add


def log_in(client: TestClient, username: str, password: str = PASSWORD) -> None:
    response = client.post(
        "/api/session", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text


def make_link(admin: TestClient, username: str, **options: object) -> str:
    """An Admin's new invite or reset link for a Member."""
    listed = admin.get("/api/members").json()["members"]
    (member_id,) = [m["id"] for m in listed if m["username"] == username]
    response = admin.post(f"/api/members/{member_id}/link", json=options)
    assert response.status_code == 201, response.text
    return response.json()["link"]


def use_link(
    client: TestClient, link: str, password: str = "a brand new password"
) -> Response:
    """Choose a password with a link, as its page does."""
    return client.post(
        "/api/password-links/use",
        json={"token": link.partition("#")[2], "password": password},
    )


@pytest.fixture
def make_audio(tmp_path: Path) -> AudioFactory:
    """Generate a tiny real audio file with ffmpeg and tag it with mutagen.

    Usage: ``make_audio("alac", title="Walk of Life", artist="Dire Straits")``.
    Tag names are mutagen's "easy" keys (title, artist, album, albumartist,
    tracknumber, discnumber, genre, date).
    """
    source_dir = tmp_path / "audio-source"
    source_dir.mkdir()
    counter = 0

    def make(fmt: str, seconds: float = 1.0, **tags: str) -> Path:
        nonlocal counter
        counter += 1
        codec, extension = AUDIO_FORMATS[fmt]
        path = source_dir / f"{counter:03d}-{fmt}.{extension}"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=440:duration={seconds}",
                "-c:a",
                codec,
                str(path),
            ],
            check=True,
        )
        if tags:
            audio = mutagen.File(path, easy=True)
            assert audio is not None
            for key, value in tags.items():
                audio[key] = value
            audio.save()
        return path

    return make


# Helpers for Import, Inbox, Library and Collection tests.

WALK_OF_LIFE = {
    "title": "Walk of Life",
    "artist": "Dire Straits",
    "album": "Brothers in Arms",
    "albumartist": "Dire Straits",
    "tracknumber": "3/9",
    "discnumber": "1/1",
    "date": "1985",
    "genre": "Rock",
}


@pytest.fixture
def admin(client: TestClient, add_member: AddMember) -> TestClient:
    """The client, logged in as the Admin michael. There are another Admin,
    anna, and a Member, mette."""
    add_member("michael", admin=True)
    add_member("anna", admin=True)
    add_member("mette")
    log_in(client, "michael")
    return client


@pytest.fixture
def michael(client: TestClient, add_member: AddMember) -> TestClient:
    """The client, logged in as michael (mette exists too)."""
    add_member("michael")
    add_member("mette")
    log_in(client, "michael")
    return client


def other_device(client: TestClient, username: str) -> TestClient:
    other = TestClient(client.app, base_url=BASE_URL)
    log_in(other, username)
    return other


def upload(client: TestClient, *paths: Path) -> dict:
    """Import files; the result of the finished Import job."""
    response = client.post(
        "/api/inbox",
        files=[("files", (p.name, p.read_bytes(), "audio/mpeg")) for p in paths],
    )
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["status"] == "done", job
    return job["result"]


def inbox(client: TestClient) -> dict:
    return client.get("/api/inbox").json()


def inbox_ids(client: TestClient) -> list[int]:
    return [t["id"] for a in inbox(client)["albums"] for t in a["tracks"]]


def add_all(client: TestClient) -> None:
    response = client.post(
        "/api/inbox/add-to-collection", json={"track_ids": inbox_ids(client)}
    )
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["status"] == "done", job


def library(client: TestClient, **params: object) -> dict:
    response = client.get("/api/library", params=params)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return response.json()


def files_under(folder: Path) -> list[str]:
    return sorted(
        p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
    )


def collection(client: TestClient, **params: object) -> dict:
    response = client.get("/api/collection", params=params)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return response.json()


def add_songs(client: TestClient, *paths: Path) -> dict[str, int]:
    """Import songs and add them to the Collection and the client's Library.
    The ids of all songs in that Library, by title."""
    upload(client, *paths)
    add_all(client)
    return {t["title"]: t["id"] for t in library(client)["tracks"]}


def add_song(client: TestClient, path: Path) -> int:
    """The id of the only song there will be in the client's Library."""
    (track_id,) = add_songs(client, path).values()
    return track_id


# A 1x1 PNG.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/"
    "eL9GtQAAAABJRU5ErkJggg=="
)
# A JPEG's first bytes are enough: covers are embedded as they are.
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def embed_artwork(path: Path, data: bytes = PNG, mime: str = "image/png") -> Path:
    audio = mutagen.File(path)
    assert audio is not None
    if path.suffix == ".mp3":
        audio.tags.add(APIC(mime=mime, type=3, data=data))  # type: ignore[union-attr]
    elif path.suffix == ".flac":
        picture = Picture()
        picture.mime, picture.type, picture.data = mime, 3, data
        audio.add_picture(picture)  # type: ignore[attr-defined]
    else:
        audio["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_PNG)]
    audio.save()
    return path


@pytest.fixture
def music(tmp_path: Path) -> Path:
    """The folder on the Admin's computer."""
    folder = tmp_path / "computer" / "Music"
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def add(make_audio: AudioFactory, music: Path) -> Callable[..., Path]:
    """Put a song in the folder, tagged by its path: "Artist/Album/01 Title.mp3"."""

    def add(path: str, **tags: str) -> Path:
        artist, album, name = path.split("/")
        number, _, title = name.rpartition(".")[0].partition(" ")
        made = make_audio(
            "mp3",
            0.1,
            **{
                "title": title,
                "artist": artist,
                "album": album,
                "tracknumber": number,
                "date": "1985",
            }
            | tags,
        )
        target = music / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(made, target)
        return target

    return add
