"""The HTTP API seam: Imports as background jobs, zip Imports and covers.

In tests the worker runs each job at once, inside the request that queued it.
"""

import dataclasses
import zipfile
from pathlib import Path

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    files_under,
    inbox,
    other_device,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_artwork import PNG

from songelier import inbox as inbox_module
from songelier import jobs
from songelier.app import create_app
from songelier.models import Job
from songelier.settings import Settings
from songelier.storage import TrackMetadata, read_artwork

# A tiny JPEG header is enough: covers are embedded as they are.
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def upload_job(client: TestClient, *files: tuple[str, bytes]) -> dict:
    response = client.post("/api/inbox", files=[("files", f) for f in files])
    assert response.status_code == 202, response.text
    return response.json()


def make_zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return path


def song(make_audio: AudioFactory, fmt: str, title: str, number: int) -> bytes:
    tags = {**WALK_OF_LIFE, "title": title, "tracknumber": str(number)}
    return make_audio(fmt, **tags).read_bytes()


def test_an_import_is_a_job_with_its_result(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    job = upload_job(michael, ("walk.mp3", song(make_audio, "mp3", "Walk", 3)))

    assert job["kind"] == "import"
    assert job["status"] == "done"
    assert (job["done"], job["total"]) == (1, 1)
    assert job["result"] == {"added": 1, "skipped": [], "ignored": []}
    assert michael.get(f"/api/jobs/{job['id']}").json() == job


def test_a_zip_is_unpacked_junk_ignored_and_broken_audio_reported(
    michael: TestClient, make_audio: AudioFactory, tmp_path: Path, settings: Settings
) -> None:
    bandcamp = make_zip(
        tmp_path / "Brothers in Arms.zip",
        {
            "Brothers in Arms/01 So Far Away.mp3": song(
                make_audio, "mp3", "So Far Away", 1
            ),
            "Brothers in Arms/02 Money for Nothing.flac": song(
                make_audio, "flac", "Money for Nothing", 2
            ),
            "Brothers in Arms/03 Broken.mp3": b"ID3 this is not audio",
            "Brothers in Arms/04 Bonus.wma": b"not supported",
            "Brothers in Arms/liner notes.pdf": b"%PDF-1.4",
            "Brothers in Arms/album.cue": b"FILE",
            "__MACOSX/Brothers in Arms/._01 So Far Away.mp3": b"resource fork",
            "Brothers in Arms/.DS_Store": b"finder",
        },
    )

    job = upload_job(michael, (bandcamp.name, bandcamp.read_bytes()))

    result = job["result"]
    assert result["added"] == 2
    assert result["skipped"] == [
        {
            "name": "Brothers in Arms.zip/Brothers in Arms/03 Broken.mp3",
            "reason": "Couldn't read this audio file. It may be damaged.",
        },
        {
            "name": "Brothers in Arms.zip/Brothers in Arms/04 Bonus.wma",
            "reason": "This audio format isn't supported.",
        },
    ]
    assert result["ignored"] == [
        "Brothers in Arms.zip/Brothers in Arms/album.cue",
        "Brothers in Arms.zip/Brothers in Arms/liner notes.pdf",
    ]
    (album,) = inbox(michael)["albums"]
    assert [t["title"] for t in album["tracks"]] == ["So Far Away", "Money for Nothing"]
    assert [t["source_name"] for t in album["tracks"]] == [
        "01 So Far Away.mp3",
        "02 Money for Nothing.flac",
    ]
    # Only the two songs are left in the Inbox folder: staging is cleaned up.
    assert len(files_under(settings.inbox_dir)) == 2


def test_a_cover_image_next_to_songs_is_embedded_when_they_have_none(
    michael: TestClient, make_audio: AudioFactory, tmp_path: Path, settings: Settings
) -> None:
    bandcamp = make_zip(
        tmp_path / "album.zip",
        {
            "Album/01.mp3": song(make_audio, "mp3", "So Far Away", 1),
            "Album/02.flac": song(make_audio, "flac", "Money for Nothing", 2),
            "Album/03.m4a": song(make_audio, "aac", "Walk of Life", 3),
            "Album/back.png": PNG + b"\x00" * 100,  # bigger, but not named cover
            "Album/cover.jpg": JPEG,
            "Other/04.mp3": song(make_audio, "mp3", "Why Worry", 4),
        },
    )

    upload_job(michael, (bandcamp.name, bandcamp.read_bytes()))

    covers = sorted(
        (read_artwork(settings.inbox_dir / f) or (b"", "none"))[1]
        for f in files_under(settings.inbox_dir)
    )
    # The three songs next to cover.jpg get it; the one in Other gets nothing.
    assert covers == ["image/jpeg", "image/jpeg", "image/jpeg", "none"]
    (album,) = inbox(michael)["albums"]
    assert "No artwork" not in album["warnings"]
    # The Member can see the cover in their Inbox; nobody else can.
    first = album["tracks"][0]
    assert first["has_artwork"]
    cover = michael.get(f"/api/tracks/{first['id']}/artwork")
    assert (cover.status_code, cover.content) == (200, JPEG)
    mette = other_device(michael, "mette")
    assert mette.get(f"/api/tracks/{first['id']}/artwork").status_code == 404


def test_loose_files_uploaded_together_share_a_cover(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload_job(
        michael,
        ("01.mp3", song(make_audio, "mp3", "So Far Away", 1)),
        ("folder.png", PNG),
    )

    (track_file,) = files_under(settings.inbox_dir)
    assert read_artwork(settings.inbox_dir / track_file) == (PNG, "image/png")


def test_jobs_are_private(michael: TestClient, make_audio: AudioFactory) -> None:
    job = upload_job(michael, ("walk.mp3", song(make_audio, "mp3", "Walk", 3)))
    mette = other_device(michael, "mette")

    assert mette.get(f"/api/jobs/{job['id']}").status_code == 404
    assert mette.get("/api/jobs").json() == {"jobs": []}
    assert [j["id"] for j in michael.get("/api/jobs").json()["jobs"]] == [job["id"]]


def test_an_unfinished_import_carries_on_after_a_restart(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    # An Import whose files were saved, but the app stopped before it ran.
    worker: jobs.Worker = michael.app.state.worker  # type: ignore[attr-defined]
    worker.paused = True
    job = upload_job(michael, ("walk.mp3", song(make_audio, "mp3", "Walk", 3)))
    assert job["status"] == "queued"
    assert inbox(michael)["count"] == 0
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.get_one(Job, job["id"]).status = "running"  # it was cut off
        db.commit()

    with TestClient(create_app(settings), base_url="https://testserver"):
        pass  # starting the app again runs what was left

    assert michael.get(f"/api/jobs/{job['id']}").json()["status"] == "done"
    assert inbox(michael)["count"] == 1


def test_a_failing_job_says_why(michael: TestClient) -> None:
    def boom(context: jobs.JobContext) -> None:
        raise RuntimeError("the disk is full")

    jobs.HANDLERS["boom"] = boom
    try:
        worker: jobs.Worker = michael.app.state.worker  # type: ignore[attr-defined]
        with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
            job = worker.submit(db, "boom", {}, member_id=None)
        with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
            failed = db.get_one(Job, job.id)
            assert (failed.status, failed.error) == ("failed", "the disk is full")
    finally:
        del jobs.HANDLERS["boom"]


@pytest.mark.parametrize("name", ["../../escape.mp3", "/etc/escape.mp3"])
def test_a_zip_cannot_write_outside_the_inbox(
    name: str, michael: TestClient, make_audio: AudioFactory, tmp_path: Path
) -> None:
    sneaky = make_zip(tmp_path / "sneaky.zip", {name: song(make_audio, "mp3", "X", 1)})

    job = upload_job(michael, (sneaky.name, sneaky.read_bytes()))

    assert job["result"]["added"] == 1
    assert not (tmp_path / "escape.mp3").exists()


def test_a_damaged_zip_is_reported(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    job = upload_job(
        michael,
        ("broken.zip", b"PK\x03\x04 not really a zip"),
        ("walk.mp3", song(make_audio, "mp3", "Walk", 3)),
    )

    assert job["result"]["added"] == 1
    assert job["result"]["skipped"] == [
        {"name": "broken.zip", "reason": "Couldn't open this zip file."}
    ]


def test_a_job_that_breaks_the_database_session_is_shown_as_failed(
    michael: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(context: jobs.JobContext) -> None:
        context.db.add(Job(kind=None))
        context.db.commit()

    monkeypatch.setitem(jobs.HANDLERS, "broken", broken)
    app = michael.app
    with Session(app.state.engine) as db:  # type: ignore[attr-defined]
        job = app.state.worker.submit(db, "broken", {}, member_id=1)  # type: ignore[attr-defined]

    shown = michael.get(f"/api/jobs/{job.id}").json()
    assert shown["status"] == "failed"
    assert "NOT NULL" in shown["error"]


DAMAGED = "Couldn't read this audio file. It may be damaged."


def test_one_bad_song_does_not_stop_an_import(
    michael: TestClient,
    make_audio: AudioFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whatever goes wrong with it: here reading, embedding a cover, saving."""
    real = inbox_module.read_metadata

    def odd(path: Path) -> TrackMetadata | None:
        metadata = real(path)
        if path.name == "1 unreadable.flac":
            raise ValueError("a tag mutagen trips over")
        if metadata and path.name == "3 unsavable.mp3":
            return dataclasses.replace(metadata, year=10**30)
        return metadata

    monkeypatch.setattr(inbox_module, "read_metadata", odd)
    names = ("1 unreadable.flac", "2 good.mp3", "3 unsavable.mp3", "4 good.mp3")
    files = [
        (name, song(make_audio, name.rsplit(".")[1], name[2:-5], n))
        for n, name in enumerate(names, start=1)
    ]

    job = upload_job(michael, *files)

    assert job["status"] == "done", job
    assert job["result"]["added"] == 2
    assert job["result"]["skipped"] == [
        {"name": names[0], "reason": DAMAGED},
        {"name": names[2], "reason": "Something went wrong with this file."},
    ]
    assert inbox(michael)["count"] == 2
    assert len(files_under(settings.inbox_dir)) == 2


def test_odd_track_numbers_are_left_out(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    files = [
        (f"{n}.flac", make_audio("flac", **{**WALK_OF_LIFE, "tracknumber": number}))
        for n, number in enumerate(("①", "²/9", "9" * 30))
    ]

    job = upload_job(michael, *((name, path.read_bytes()) for name, path in files))

    assert job["result"]["added"] == 3, job
    (album,) = inbox(michael)["albums"]
    assert [t["track_number"] for t in album["tracks"]] == [None] * 3


def test_a_cover_too_big_for_a_flac_is_passed_over(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    """A picture in a FLAC file can't be larger than 16 MB."""
    big = PNG + b"\0" * 17_000_000

    job = upload_job(
        michael, ("a.flac", song(make_audio, "flac", "A", 1)), ("cover.png", big)
    )

    assert job["result"] == {"added": 1, "skipped": [], "ignored": []}
    assert "No artwork" in inbox(michael)["albums"][0]["warnings"]


def test_raw_aac_is_reported_as_unsupported(michael: TestClient) -> None:
    job = upload_job(michael, ("walk.aac", b"\xff\xf1\x50\x80" + b"\0" * 64))

    assert job["result"]["skipped"] == [
        {"name": "walk.aac", "reason": "This audio format isn't supported."}
    ]


def test_nothing_of_a_damaged_zip_is_imported(
    michael: TestClient, make_audio: AudioFactory, tmp_path: Path, settings: Settings
) -> None:
    songs = {f"{n}.mp3": song(make_audio, "mp3", f"S{n}", n) for n in (1, 2)}
    data = bytearray(make_zip(tmp_path / "a.zip", songs).read_bytes())
    data[data.index(songs["2.mp3"]) + 1000] ^= 0xFF  # fails its checksum

    job = upload_job(michael, ("album.zip", bytes(data)))

    assert job["result"] == {
        "added": 0,
        "skipped": [{"name": "album.zip", "reason": "Couldn't open this zip file."}],
        "ignored": [],
    }
    assert files_under(settings.inbox_dir) == []
