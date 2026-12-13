"""The HTTP API seam: adding Inbox Tracks to the Collection, as a job.

The files are moved to the music folder, which may be on a network share. No
restart, failure or other job may lose a song or leave it half added.
"""

import shutil
from pathlib import Path

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox,
    inbox_ids,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.app import create_app
from songelier.jobs import Worker
from songelier.settings import Settings
from songelier.storage.models import Job, Track

SONG = "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
BEING_ADDED = "These songs are being added to the Collection."


def worker(client: TestClient) -> Worker:
    return client.app.state.worker  # type: ignore[attr-defined]


def add(client: TestClient, ids: list[int]) -> dict:
    response = client.post("/api/inbox/add-to-collection", json={"track_ids": ids})
    assert response.status_code == 202, response.text
    return response.json()


def test_adding_is_a_job_with_its_result(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE), make_audio("mp3", title="B"))

    job = add(michael, inbox_ids(michael))

    assert job["kind"] == "add_to_collection"
    assert (job["status"], job["done"], job["total"]) == ("done", 2, 2)
    assert job["result"] == {"added": 2}
    assert inbox(michael)["count"] == 0
    assert library(michael)["total"] == 2
    assert files_under(settings.inbox_dir) == []


@pytest.mark.parametrize("moved", [True, False], ids=["moved", "half copied"])
def test_adding_cut_off_by_a_restart_is_finished(
    michael: TestClient, make_audio: AudioFactory, settings: Settings, moved: bool
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    (track_id,) = inbox_ids(michael)
    (waiting,) = [settings.inbox_dir / f for f in files_under(settings.inbox_dir)]
    whole = waiting.read_bytes()
    target = settings.music_root / SONG
    target.parent.mkdir(parents=True)
    if moved:
        shutil.move(waiting, target)
    else:
        target.write_bytes(whole[:1000])
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.add(
            Job(
                kind="add_to_collection",
                status="running",
                member_id=db.get_one(Track, track_id).imported_by_id,
                payload={"track_ids": [track_id]},
                result={"added": 0, "moving": SONG},
            )
        )
        db.commit()

    with TestClient(create_app(settings), base_url="https://testserver"):
        pass  # starting again finishes the job

    assert inbox(michael)["count"] == 0
    assert [t["id"] for t in library(michael)["tracks"]] == [track_id]
    assert files_under(settings.music_root) == [SONG]
    assert target.read_bytes() == whole
    assert files_under(settings.inbox_dir) == []


def test_a_song_that_could_not_be_moved_stays_in_the_inbox(
    michael: TestClient,
    make_audio: AudioFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(michael)

    def full(source: Path, target: Path) -> None:
        target.write_bytes(source.read_bytes()[:1000])
        raise OSError("No space left on device")

    with monkeypatch.context() as patch:
        patch.setattr("songelier.storage.files.shutil.move", full)
        job = add(michael, ids)

    assert (job["status"], job["error"]) == ("failed", "No space left on device")
    assert inbox_ids(michael) == ids
    assert files_under(settings.music_root) == []
    assert add(michael, ids)["status"] == "done"
    assert files_under(settings.music_root) == [SONG]


def test_an_edit_still_waiting_is_saved_before_the_song_is_added(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(michael)
    worker(michael).paused = True
    edit = {"track_ids": ids, "changes": {"title": "Fixed"}}
    assert michael.post("/api/inbox/edit", json=edit).json()["status"] == "queued"
    assert add(michael, ids)["status"] == "queued"

    worker(michael).paused = False
    worker(michael).run_queued()

    assert [t["title"] for t in library(michael)["tracks"]] == ["Fixed"]


def test_songs_being_added_are_left_alone_until_then(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE), make_audio("mp3", title="B"))
    first, second = sorted(inbox_ids(michael))
    worker(michael).paused = True
    add(michael, [first])

    refused = [
        michael.post("/api/inbox/add-to-collection", json={"track_ids": [first]}),
        michael.post("/api/inbox/discard", json={"track_ids": [first, second]}),
        michael.post(
            "/api/inbox/edit", json={"track_ids": [first], "changes": {"title": "X"}}
        ),
    ]

    for response in refused:
        assert response.status_code == 409
        assert response.json() == {"detail": BEING_ADDED}
    # The others can still be added.
    assert add(michael, [second])["status"] == "queued"


def test_two_members_adding_the_same_song_both_keep_their_file(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    mette = other_device(michael, "mette")
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    upload(mette, make_audio("mp3", seconds=2, **WALK_OF_LIFE))
    worker(michael).paused = True
    for client in (michael, mette):
        add(client, inbox_ids(client))

    worker(michael).paused = False
    worker(michael).run_queued()

    files = files_under(settings.music_root)
    assert files == [SONG.replace(".mp3", " 2.mp3"), SONG]
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        assert sorted(db.scalars(select(Track.path))) == files


def test_adding_again_after_everything_is_added_is_refused(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(michael)
    add_all(michael)

    response = michael.post("/api/inbox/add-to-collection", json={"track_ids": ids})

    assert response.status_code == 404
