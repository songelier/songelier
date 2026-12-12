"""The HTTP API seam: what a request may make the server read and store.

Uploads are refused before they are read when nobody is logged in, every
request has a size limit, and neither an upload nor a zip can fill the disk.
"""

import io
import shutil
import zipfile
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from conftest import (
    BASE_URL,
    PASSWORD,
    WALK_OF_LIFE,
    AudioFactory,
    log_in,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from subsonic_schema import make_key
from test_artwork import PNG

from songelier import storage
from songelier.app import create_app
from songelier.members import create_member
from songelier.settings import Settings

MB = 1_000_000
UPLOADS = ["/api/inbox", "/api/inbox/artwork", "/api/collection/artwork"]


@pytest.fixture
def small(settings: Settings) -> Iterator[TestClient]:
    """The app with a 3 MB limit on Imports, logged in as anna."""
    app = create_app(replace(settings, max_import_bytes=3 * MB))
    with TestClient(app, base_url=BASE_URL) as client:
        with Session(app.state.engine) as db:
            create_member(db, "anna", PASSWORD)
            db.commit()
        log_in(client, "anna")
        yield client


def send_chunks(
    client: TestClient, path: str, chunks: int, **headers: str
) -> tuple[int, int]:
    """POST a multipart body of 100 kB chunks without stating its length, as
    the server would see it: the answer's status, and the chunks it read."""
    read = 0
    answered: list[int] = []
    start = (
        b'--x\r\nContent-Disposition: form-data; name="files"; filename="a.mp3"\r\n\r\n'
    )

    async def receive() -> dict[str, Any]:
        nonlocal read
        read += 1
        body = start if read == 1 else b"\0" * 100_000
        return {"type": "http.request", "body": body, "more_body": read < chunks}

    async def send(message: Any) -> None:
        if message["type"] == "http.response.start":
            answered.append(message["status"])

    given = {"content-type": "multipart/form-data; boundary=x", **headers}
    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "scheme": "https",
        "server": ("testserver", 443),
        "client": ("testclient", 1),
        "headers": [(k.encode(), v.encode()) for k, v in given.items()],
    }
    assert client.portal is not None
    client.portal.call(client.app, scope, receive, send)
    return answered[0], read


def staged(settings: Settings) -> list[Path]:
    return [p for p in settings.inbox_dir.rglob("*") if p.is_file()]


def zip_of(entries: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return out.getvalue()


def free_space(monkeypatch: pytest.MonkeyPatch, free: int) -> None:
    usage = shutil.disk_usage("/")._replace(free=free)
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda path: usage)


@pytest.mark.parametrize("path", UPLOADS)
def test_an_upload_without_a_login_is_refused_unread(
    path: str, client: TestClient
) -> None:
    assert send_chunks(client, path, 5) == (401, 0)
    assert send_chunks(client, path, 5, cookie="__Host-session=made-up") == (401, 0)


@pytest.mark.parametrize("path", ["/rest/ping", "/rest/getAlbumList2.view"])
def test_phone_apps_can_only_send_small_requests(path: str, client: TestClient) -> None:
    status, read = send_chunks(client, path, 1000)

    assert status == 413
    assert read < 15


def test_other_requests_are_small_too(client: TestClient) -> None:
    huge = {"username": "anna", "password": "x" * 2 * MB}

    assert client.post("/api/session", json=huge).status_code == 413


def test_a_long_list_of_songs_is_not_too_large(michael: TestClient) -> None:
    """Selecting everything in a big Collection sends every id. (Some builds of
    SQLite, CI's among them, take at most 32,766 in a query; the image's takes
    250,000.)"""
    ids = list(range(100_000, 130_000))

    response = michael.post("/api/library/add", json={"track_ids": ids})

    assert response.status_code == 404  # read, and no such songs


def test_an_import_over_the_limit_is_refused(
    small: TestClient, settings: Settings
) -> None:
    stated = small.post("/api/inbox", files={"files": ("a.mp3", b"\0" * 4 * MB)})
    cookie = f"__Host-session={small.cookies['__Host-session']}"
    unstated, read = send_chunks(small, "/api/inbox", 1000, cookie=cookie)

    assert stated.status_code == unstated == 413
    assert read < 35  # 3 MB and a little
    assert staged(settings) == []


def test_an_import_under_the_limit_may_be_larger_than_other_requests(
    small: TestClient, make_audio: AudioFactory
) -> None:
    song = make_audio("mp3", **WALK_OF_LIFE).read_bytes()
    files = [("files", ("a.mp3", song)), ("files", ("b.pdf", b"\0" * 2 * MB))]

    job = small.post("/api/inbox", files=files).json()

    assert (job["status"], job["result"]["added"]) == ("done", 1)


def test_the_import_limit_comes_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings.from_env().max_import_bytes == 10_000 * MB
    monkeypatch.setenv("SONGELIER_MAX_IMPORT_GB", "2.5")
    assert Settings.from_env().max_import_bytes == 2_500 * MB


def test_a_cover_over_the_limit_is_refused(michael: TestClient) -> None:
    files = {"image": ("cover.png", PNG + b"\0" * 25 * MB)}

    for where in ("inbox", "collection"):
        response = michael.post(
            f"/api/{where}/artwork", data={"track_ids": [1]}, files=files
        )
        assert response.status_code == 413


def test_a_zip_that_unpacks_to_too_much_is_skipped(
    small: TestClient, settings: Settings, make_audio: AudioFactory
) -> None:
    song = make_audio("mp3", **WALK_OF_LIFE).read_bytes()
    bomb = zip_of({"01.mp3": song, "big.bin": b"\0" * 4 * MB})
    assert len(bomb) < MB
    files = [("files", ("bomb.zip", bomb)), ("files", ("walk.mp3", song))]

    job = small.post("/api/inbox", files=files).json()

    assert job["status"] == "done"
    assert job["result"]["added"] == 1  # the song next to it
    assert job["result"]["skipped"] == [
        {"name": "bomb.zip", "reason": "This zip is too big when unpacked."}
    ]
    assert len(staged(settings)) == 1


def test_several_zips_share_the_limit(small: TestClient) -> None:
    part = zip_of({"big.bin": b"\0" * 2 * MB})
    files = [("files", (f"{n}.zip", part)) for n in range(3)]

    job = small.post("/api/inbox", files=files).json()

    assert [s["name"] for s in job["result"]["skipped"]] == ["1.zip", "2.zip"]


def test_a_zip_with_too_many_files_is_skipped(
    michael: TestClient, monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    monkeypatch.setattr(storage, "MAX_ZIP_FILES", 3)
    crowd = zip_of({f"{n}.txt": b"x" for n in range(4)})

    job = michael.post("/api/inbox", files={"files": ("crowd.zip", crowd)}).json()

    assert job["result"]["skipped"] == [
        {"name": "crowd.zip", "reason": "This zip holds too many files."}
    ]
    assert staged(settings) == []


def test_an_encrypted_zip_is_reported(michael: TestClient, settings: Settings) -> None:
    data = bytearray(zip_of({"01.mp3": b"secret"}))
    # Mark the entry as encrypted, in its own header and the directory's.
    data[6] |= 1
    data[data.index(b"PK\x01\x02") + 8] |= 1

    job = michael.post("/api/inbox", files={"files": ("a.zip", bytes(data))}).json()

    assert job["status"] == "done"
    assert job["result"]["skipped"] == [
        {"name": "a.zip", "reason": "Couldn't open this zip file."}
    ]
    assert staged(settings) == []


def test_an_upload_is_refused_when_the_disk_is_nearly_full(
    michael: TestClient, monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    cookie = f"__Host-session={michael.cookies['__Host-session']}"
    # Room for itself, but not for what must stay free.
    free_space(monkeypatch, storage.KEEP_FREE + 100)

    response = michael.post("/api/inbox", files={"files": ("a.mp3", b"\0" * 1000)})
    free_space(monkeypatch, storage.KEEP_FREE - 1)
    unstated, read = send_chunks(michael, "/api/inbox", 1000, cookie=cookie)

    assert response.status_code == unstated == 507
    assert "disk space" in response.json()["detail"]
    assert read == 0
    assert staged(settings) == []


def test_a_zip_is_skipped_when_the_disk_gets_nearly_full(
    michael: TestClient, monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    roomy = zip_of({"big.bin": b"\0" * 4 * MB})
    free_space(monkeypatch, storage.KEEP_FREE + MB)

    job = michael.post("/api/inbox", files={"files": ("big.zip", roomy)}).json()

    assert job["result"]["skipped"] == [
        {
            "name": "big.zip",
            "reason": "The server has too little disk space left to unpack this zip.",
        }
    ]
    assert staged(settings) == []


def test_phone_apps_still_log_in_with_a_form(michael: TestClient) -> None:
    form = {"apiKey": make_key(michael), "f": "json"}

    answer = michael.post("/rest/ping", data=form).json()

    assert answer["subsonic-response"]["status"] == "ok"
