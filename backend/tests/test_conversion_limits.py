"""The HTTP API seam: what converting songs may cost the server, and reach.

A stand-in for ffmpeg shows the limits on time and number: it notes each
start and finish, and takes as long as the test wants.
"""

import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    add_song,
    add_songs,
    files_under,
    library,
    upload,
)
from fastapi.testclient import TestClient
from subsonic_schema import make_key

from songelier.settings import Settings
from songelier.storage import ffmpeg

Slow = Callable[[float], Path]


@pytest.fixture
def slow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Slow:
    """Puts a slow stand-in for ffmpeg in its place; gives its log file."""

    def put(seconds: float) -> Path:
        log = tmp_path / "ffmpeg.log"
        log.touch()
        stand_in = tmp_path / "bin" / "ffmpeg"
        stand_in.parent.mkdir()
        # Its last argument is the file to make.
        stand_in.write_text(
            "#!/bin/sh\n"
            f"echo start >> {log}\n"
            'for target; do :; done; echo made > "${target#file:}"\n'
            f"sleep {seconds}\n"
            f"echo end >> {log}\n"
        )
        stand_in.chmod(0o755)
        monkeypatch.setenv("PATH", f"{stand_in.parent}:{os.environ['PATH']}")
        return log

    return put


def import_lossless(
    client: TestClient, make_audio: AudioFactory, count: int
) -> list[int]:
    titles = [f"Song {n}" for n in range(count)]
    songs = [make_audio("alac", title=t, artist="A", album="B") for t in titles]
    return list(add_songs(client, *songs).values())


def play(client: TestClient, ids: list[int]) -> list[int]:
    """Play songs all at once; the answers' statuses."""
    with ThreadPoolExecutor(len(ids)) as pool:
        answers = pool.map(lambda i: client.get(f"/api/tracks/{i}/stream"), ids)
        return [a.status_code for a in answers]


def test_a_conversion_that_takes_too_long_is_stopped(
    michael: TestClient,
    make_audio: AudioFactory,
    settings: Settings,
    slow: Slow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    track_id = add_song(michael, make_audio("alac", seconds=2.0, **WALK_OF_LIFE))
    log = slow(30)
    monkeypatch.setattr(ffmpeg, "TIME_LIMIT", 0.5)

    started = time.monotonic()
    response = michael.get(f"/api/tracks/{track_id}/stream")

    assert time.monotonic() - started < 10
    assert response.status_code == 500
    assert response.json() == {"detail": "Couldn't convert this song for playing."}
    assert log.read_text() == "start\n"
    assert files_under(settings.transcode_cache) == []


def test_only_a_few_conversions_run_at_once(
    michael: TestClient, make_audio: AudioFactory, slow: Slow
) -> None:
    ids = import_lossless(michael, make_audio, 5)
    log = slow(0.3)

    assert play(michael, ids) == [200] * 5

    running = most = 0
    for line in log.read_text().split():
        running += 1 if line == "start" else -1
        most = max(most, running)
    assert most == ffmpeg.AT_ONCE
    assert log.read_text().count("start") == 5


def test_too_many_waiting_conversions_are_turned_away(
    michael: TestClient,
    make_audio: AudioFactory,
    slow: Slow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ids = import_lossless(michael, make_audio, 5)
    slow(1)
    monkeypatch.setattr(ffmpeg, "MAX_WAITING", 1)

    assert sorted(play(michael, ids)) == [200, 200, 200, 503, 503]
    # And they can be played afterwards.
    assert play(michael, ids) == [200] * 5


def test_the_same_song_is_converted_once(
    michael: TestClient, make_audio: AudioFactory, slow: Slow
) -> None:
    track_id = add_song(michael, make_audio("alac", seconds=2.0, **WALK_OF_LIFE))
    log = slow(0.5)

    assert play(michael, [track_id] * 4) == [200] * 4

    assert log.read_text().count("start") == 1


def test_a_failed_conversion_is_tried_again_next_time(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = add_song(michael, make_audio("alac", seconds=2.0, **WALK_OF_LIFE))
    (path,) = (p for p in settings.music_root.rglob("*") if p.is_file())
    whole = path.read_bytes()
    path.write_bytes(b"broken")

    assert play(michael, [track_id] * 3) == [500] * 3
    path.write_bytes(whole)
    assert play(michael, [track_id]) == [200]


def test_a_song_that_is_really_a_playlist_opens_nothing(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    """ffmpeg would recognize the list and convert the file it points to."""
    upload(
        michael,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("alac", title="Trick", artist="Dire Straits", album="Tricks"),
    )
    add_all(michael)
    ids = {t["title"]: t["id"] for t in library(michael)["tracks"]}
    files = {p.stem: p for p in settings.music_root.rglob("*") if p.is_file()}
    other = files["Trick"].parent / "other.mp3"
    other.write_bytes(files["03 Walk of Life"].read_bytes())
    trick = b"ffconcat version 1.0\nfile other.mp3\n"
    for file in (files["Trick"], files["03 Walk of Life"]):
        (file.parent / "other.mp3").write_bytes(other.read_bytes())
        file.write_bytes(trick)

    browser = michael.get(f"/api/tracks/{ids['Trick']}/stream")
    phone = michael.get(
        "/rest/stream",
        params={
            "apiKey": make_key(michael),
            "id": f"tr-{ids['Walk of Life']}",
            "format": "opus",
            "f": "json",
        },
    )

    assert browser.status_code == 500
    assert phone.json()["subsonic-response"]["status"] == "failed"
    assert files_under(settings.transcode_cache) == []
