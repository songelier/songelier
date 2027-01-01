"""The Watched folder (ADR-0012): what another program puts in a folder comes in
by itself, as a Migration without a Member. Songelier never changes that folder,
and a song whose file the program replaces with a better one gets that file."""

import dataclasses
import os
import shutil
import time
from pathlib import Path

import pytest
from conftest import (
    AudioFactory,
    add_songs,
    collection,
    files_under,
    inbox,
    library,
)
from fastapi.testclient import TestClient
from migrating import current, scan
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.migration import watched
from songelier.migration.watched import look_now
from songelier.settings import Settings
from songelier.storage.models import Migration, Track

AN_HOUR = 3600


@pytest.fixture
def settings(settings: Settings, tmp_path: Path) -> Settings:
    folder = tmp_path / "lidarr"
    folder.mkdir()
    return dataclasses.replace(settings, watched_folder=folder)


@pytest.fixture
def folder(settings: Settings) -> Path:
    assert settings.watched_folder
    return settings.watched_folder


@pytest.fixture
def put(make_audio: AudioFactory, folder: Path):
    """Put a song in the Watched folder, tagged by its path, as the other program
    does: "Artist/Album/01 Title.mp3". It was written an hour ago, unless
    `fresh`."""

    def put(
        path: str,
        fmt: str = "mp3",
        fresh: bool = False,
        seconds: float = 0.1,
        **tags: str,
    ) -> Path:
        artist, album, name = path.split("/")
        number, _, title = name.rpartition(".")[0].partition(" ")
        made = make_audio(
            fmt,
            seconds,
            **{
                "title": title,
                "artist": artist,
                "album": album,
                "tracknumber": number,
                "date": "2001",
            }
            | tags,
        )
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(made, target)
        if not fresh:
            age(target)
        return target

    return put


def age(path: Path, seconds: float = AN_HOUR) -> None:
    then = time.time() - seconds
    os.utime(path, (then, then))


def look(client: TestClient) -> None:
    """Have the folder looked through; the round runs at once in tests."""
    app = client.app
    with Session(app.state.engine) as db:  # type: ignore[attr-defined]
        look_now(db, app.state.worker)  # type: ignore[attr-defined]


def rounds(admin: TestClient) -> list[dict]:
    listed = admin.get("/api/migrations").json()["migrations"]
    return [m for m in listed if m["watched"]]


def last_report(admin: TestClient) -> dict:
    (latest, *_) = rounds(admin)
    return admin.get(f"/api/migrations/{latest['id']}/report").json()


def songs(client: TestClient) -> dict[str, dict]:
    return {t["title"]: t for t in collection(client)["tracks"]}


def codecs(client: TestClient) -> list[str]:
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        return list(db.scalars(select(Track.codec).order_by(Track.id)))


def snapshot(folder: Path) -> dict[str, tuple[int, int, bytes]]:
    return {
        name: (
            (folder / name).stat().st_size,
            (folder / name).stat().st_mtime_ns,
            (folder / name).read_bytes(),
        )
        for name in files_under(folder)
    }


def test_new_music_comes_into_the_collection_and_nobodys_library(
    admin: TestClient, put, folder: Path, settings: Settings
) -> None:
    put("The Owls/Night/01 Moon.mp3")
    put("The Owls/Night/02 Stars.mp3")
    before = snapshot(folder)

    look(admin)

    assert sorted(songs(admin)) == ["Moon", "Stars"]
    assert library(admin)["tracks"] == []
    assert files_under(settings.music_root) == [
        "The Owls/Night/01 Moon.mp3",
        "The Owls/Night/02 Stars.mp3",
    ]
    assert snapshot(folder) == before  # never changed
    (round_,) = rounds(admin)
    assert round_["folder"] == str(folder.resolve())
    assert round_["albums"] == 1
    assert round_["songs"] == 2
    report = last_report(admin)
    assert report["outcome"]["started_by"] == "miles"
    assert report["outcome"]["member"] is None
    text = admin.get(f"/api/migrations/{round_['id']}/report.txt").text
    assert text.lstrip("\ufeff").startswith(
        f"The Watched folder {folder.resolve()}\n"
        "Held-back Albums go into the Inbox of miles\n"
    )
    # Rounds don't keep an Admin from starting a Migration of their own.
    assert current(admin) is None


def test_a_look_that_finds_nothing_new_leaves_nothing_behind(
    admin: TestClient, put
) -> None:
    look(admin)
    assert rounds(admin) == []

    put("The Owls/Night/01 Moon.mp3")
    look(admin)
    look(admin)

    assert len(rounds(admin)) == 1
    assert len(collection(admin)["tracks"]) == 1


def test_only_what_is_new_comes_in_later(admin: TestClient, put) -> None:
    put("The Owls/Night/01 Moon.mp3")
    look(admin)
    put("The Owls/Night/02 Stars.mp3")

    look(admin)

    assert sorted(songs(admin)) == ["Moon", "Stars"]
    assert last_report(admin)["outcome"]["songs"] == 1
    assert len(rounds(admin)) == 2


def test_a_file_that_is_still_being_written_waits(admin: TestClient, put) -> None:
    moon = put("The Owls/Night/01 Moon.mp3", fresh=True)

    look(admin)
    assert collection(admin)["tracks"] == []

    age(moon)
    look(admin)
    assert sorted(songs(admin)) == ["Moon"]


def test_an_album_with_wrong_tags_is_held_back_for_the_admin(
    admin: TestClient, put
) -> None:
    put("The Owls/Night/01 Moon.mp3", tracknumber="")

    look(admin)

    assert collection(admin)["tracks"] == []
    (album,) = inbox(admin)["albums"]
    assert album["held_back"] is True
    assert album["for_member"] is None


def test_an_album_in_the_collection_is_completed_not_doubled(
    admin: TestClient, put, make_audio: AudioFactory
) -> None:
    moon = make_audio("mp3", 0.1, title="Moon", artist="The Owls", album="Night")
    tags = mutagen_tags(moon)
    tags["tracknumber"] = "1"
    tags.save()
    add_songs(admin, moon)
    put("The Owls/Night/01 Moon.mp3")
    put("The Owls/Night/02 Stars.mp3")

    look(admin)

    assert sorted(t["title"] for t in collection(admin)["tracks"]) == [
        "Moon",
        "Stars",
    ]
    outcome = last_report(admin)["outcome"]
    assert outcome["songs"] == 1
    assert outcome["there"] == 1
    assert outcome["replaced"] == []  # it didn't come from the Watched folder


def mutagen_tags(path: Path):
    import mutagen

    audio = mutagen.File(path, easy=True)
    assert audio is not None
    return audio


def test_a_better_file_replaces_the_songs(
    admin: TestClient, put, folder: Path, settings: Settings
) -> None:
    moon = put("The Owls/Night/01 Moon.mp3")
    look(admin)
    track_id = songs(admin)["Moon"]["id"]
    # Someone has it in their Library, with a rating.
    assert admin.post("/api/library/add", json={"track_ids": [track_id]}).is_success
    assert admin.patch(f"/api/library/{track_id}", json={"rating": 5}).is_success

    moon.unlink()  # as the other program does
    put("The Owls/Night/01 Moon.flac", "flac")
    look(admin)

    moon_now = songs(admin)["Moon"]
    assert moon_now["id"] == track_id
    (mine,) = library(admin)["tracks"]
    assert mine["rating"] == 5
    assert files_under(settings.music_root) == ["The Owls/Night/01 Moon.flac"]
    with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
        track = db.get_one(Track, track_id)
        assert track.codec == "flac"
        assert track.source_path == "The Owls/Night/01 Moon.flac"
    outcome = last_report(admin)["outcome"]
    assert outcome["replaced"] == [
        {
            "song": "The Owls: Night: Moon",
            "path": "The Owls/Night/01 Moon.flac",
            "reason": None,
        }
    ]
    assert outcome["songs"] == 0
    assert outcome["there"] == 0
    assert outcome["better"] == []


def test_a_spelling_fixed_in_songelier_stays_with_the_better_file(
    admin: TestClient, put, settings: Settings
) -> None:
    moon = put("The Owls/Night/01 Moon.mp3")
    look(admin)
    track_id = songs(admin)["Moon"]["id"]
    response = admin.post(
        "/api/collection/edit",
        json={"track_ids": [track_id], "changes": {"title": "The Moon!"}},
    )
    assert response.json()["status"] == "done", response.text

    moon.unlink()
    put("The Owls/Night/01 Moon.flac", "flac")
    look(admin)

    assert codecs(admin) == ["flac"]
    assert files_under(settings.music_root) == ["The Owls/Night/01 The Moon!.flac"]
    stored = mutagen_tags(settings.music_root / "The Owls/Night/01 The Moon!.flac")
    assert stored["title"] == ["The Moon!"]


def test_a_file_that_changed_in_its_place_replaces_the_songs(
    admin: TestClient, put, folder: Path, settings: Settings
) -> None:
    moon = put("The Owls/Night/01 Moon.mp3")
    look(admin)
    track_id = songs(admin)["Moon"]["id"]

    moon.unlink()
    put("The Owls/Night/01 Moon.mp3", genre="Ambient")  # retagged, say
    look(admin)

    assert songs(admin)["Moon"]["id"] == track_id
    assert [r["path"] for r in last_report(admin)["outcome"]["replaced"]] == [
        "The Owls/Night/01 Moon.mp3"
    ]
    assert files_under(settings.music_root) == ["The Owls/Night/01 Moon.mp3"]


def test_an_edited_song_keeps_its_file(
    admin: TestClient, put, settings: Settings
) -> None:
    moon = put("The Owls/Night/01 Moon.mp3")
    look(admin)
    track_id = songs(admin)["Moon"]["id"]
    response = admin.post(
        "/api/collection/edit",
        json={"track_ids": [track_id], "changes": {"title": "Full Moon"}},
    )
    assert response.json()["status"] == "done", response.text

    moon.unlink()
    put("The Owls/Night/01 Moon.flac", "flac")
    look(admin)

    assert codecs(admin) == ["mp3"]
    assert files_under(settings.music_root) == ["The Owls/Night/01 Full Moon.mp3"]
    (not_replaced,) = last_report(admin)["outcome"]["not_replaced"]
    assert not_replaced["reason"] == watched.EDITED


def test_a_second_file_of_a_song_that_is_still_there_is_ignored(
    admin: TestClient, put, settings: Settings
) -> None:
    put("The Owls/Night/01 Moon.mp3")
    look(admin)

    put("The Owls/Night/01 Moon.flac", "flac")
    look(admin)

    assert codecs(admin) == ["mp3"]
    (not_replaced,) = last_report(admin)["outcome"]["not_replaced"]
    assert not_replaced["reason"] == watched.STILL_THERE


def test_a_round_waits_while_an_admins_migration_sends_music(
    admin: TestClient, put, music: Path, add
) -> None:
    add("The Larks/Dawn/01 Sunrise.mp3")
    at = scan(admin, music)
    assert admin.post(f"{at}/upload").status_code == 200
    put("The Owls/Night/01 Moon.mp3")

    look(admin)
    assert rounds(admin) == []

    admin.post(f"{at}/stop", json={"keep": False})
    look(admin)
    assert len(rounds(admin)) == 1


def test_admins_cant_drive_a_round(admin: TestClient, put) -> None:
    put("The Owls/Night/01 Moon.mp3")
    look(admin)
    (round_,) = rounds(admin)

    response = admin.delete(f"/api/migrations/{round_['id']}")
    assert response.status_code == 403


def test_a_missing_folder_changes_nothing(admin: TestClient, put, folder: Path) -> None:
    put("The Owls/Night/01 Moon.mp3")
    look(admin)
    shutil.rmtree(folder)
    folder.mkdir()  # the share is away

    look(admin)

    with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.scalar(select(Migration.id).where(~Migration.watched)) is None
    assert len(collection(admin)["tracks"]) == 1
    assert len(rounds(admin)) == 1


def test_a_round_that_failed_is_finished_by_the_next_look(
    admin: TestClient, put, monkeypatch: pytest.MonkeyPatch
) -> None:
    put("The Owls/Night/01 Moon.mp3")
    put("The Owls/Night/02 Stars.mp3")
    taken = watched.take_in
    calls = 0

    def fails_once(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError(5, "The NAS went away")
        return taken(*args, **kwargs)

    monkeypatch.setattr(watched, "take_in", fails_once)
    look(admin)
    assert collection(admin)["tracks"] == []
    assert rounds(admin) == []

    look(admin)

    assert sorted(songs(admin)) == ["Moon", "Stars"]
    (round_,) = rounds(admin)
    assert round_["songs"] == 2


def stall(path: Path) -> bytes:
    """Leave only the first half of a file, as a copy that stalled long ago does.
    Gives the whole file."""
    whole = path.read_bytes()
    path.write_bytes(whole[: len(whole) // 2])
    age(path)
    return whole


def finish_copy(path: Path, whole: bytes) -> None:
    path.write_bytes(whole)
    age(path, AN_HOUR / 2)


def test_a_song_whose_copy_stalled_gets_the_whole_file_when_it_is_done(
    admin: TestClient, put, settings: Settings
) -> None:
    moon = put("The Owls/Night/01 Moon.mp3", seconds=6)
    whole = stall(moon)

    look(admin)
    (half,) = collection(admin)["tracks"]
    stored = settings.music_root / "The Owls/Night/01 Moon.mp3"
    assert stored.stat().st_size < len(whole) * 0.6

    finish_copy(moon, whole)
    look(admin)

    (song,) = collection(admin)["tracks"]
    assert song["id"] == half["id"]
    assert files_under(settings.music_root) == ["The Owls/Night/01 Moon.mp3"]
    assert stored.stat().st_size > len(whole) * 0.9
    assert [r["path"] for r in last_report(admin)["outcome"]["replaced"]] == [
        "The Owls/Night/01 Moon.mp3"
    ]


def test_a_song_whose_copy_stalled_unreadably_comes_in_when_it_is_done(
    admin: TestClient, put
) -> None:
    moon = put("The Owls/Night/01 Moon.m4a", "aac", seconds=6)
    whole = stall(moon)

    look(admin)
    assert collection(admin)["tracks"] == []
    left = last_report(admin)["plan"]["left_behind"]
    assert left == [
        {"reason": "Files that can't be read", "names": ["The Owls/Night/01 Moon.m4a"]}
    ]

    finish_copy(moon, whole)
    look(admin)

    assert sorted(songs(admin)) == ["Moon"]
    assert last_report(admin)["outcome"]["songs"] == 1
