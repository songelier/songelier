"""Transcode cache housekeeping: copies of Tracks that no longer exist go, a
size cap removes the copies used least recently, and the CLI wipes it all.
Tested through the tidy run the app does at startup and each night, the
phone's stream method and the CLI."""

import dataclasses
import os
import time
from pathlib import Path

import pytest
from conftest import (
    BASE_URL,
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    library,
    upload,
)
from fastapi.testclient import TestClient
from subsonic_schema import make_key
from typer.testing import CliRunner

from songelier import transcode_cache
from songelier.app import create_app
from songelier.cli import app
from songelier.settings import ENV_PREFIX, Settings

runner = CliRunner()
DAY = 24 * 60 * 60


def songs(michael: TestClient, make_audio: AudioFactory, *titles: str) -> list[int]:
    """Songs in the Collection, each played once on a phone at 64 kbps so it
    has a copy in the cache; their ids in the order given."""
    upload(
        michael,
        *[
            make_audio("flac", seconds=2.0, **{**WALK_OF_LIFE, "title": t})
            for t in titles
        ],
    )
    add_all(michael)
    ids = {t["title"]: t["id"] for t in library(michael)["tracks"]}
    key = make_key(michael)
    for title in titles:
        play(michael, key, ids[title])
    return [ids[title] for title in titles]


def play(client: TestClient, key: str, track_id: int) -> None:
    params = {"apiKey": key, "id": f"tr-{track_id}", "maxBitRate": "64"}
    assert client.get("/rest/stream", params=params).status_code == 200


def copy(settings: Settings, track_id: int) -> Path:
    return settings.transcode_cache / "mp3-64" / f"{track_id}.mp3"


def used(path: Path, seconds_ago: float) -> None:
    """Pretend the copy was last used a while ago."""
    then = time.time() - seconds_ago
    os.utime(path, (then, then))


def tidy(client: TestClient, settings: Settings) -> transcode_cache.Tidied:
    engine = client.app.state.engine  # type: ignore[attr-defined]
    return transcode_cache.tidy(settings, engine)


def test_copies_of_tracks_that_no_longer_exist_are_removed(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    [walk] = songs(michael, make_audio, "Walk of Life")
    orphan = settings.transcode_cache / "flac" / "999.flac"
    orphan.parent.mkdir()
    orphan.write_bytes(b"x" * 1000)

    tidied = tidy(michael, settings)

    assert files_under(settings.transcode_cache) == [f"mp3-64/{walk}.mp3"]
    assert (tidied.removed, tidied.freed) == (1, 1000)


def test_leftovers_of_crashed_conversions_are_removed_after_a_day(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    [walk] = songs(michael, make_audio, "Walk of Life")
    old = copy(settings, walk).with_name(".0123abcd.mp3")
    old.write_bytes(b"cut off")
    used(old, 2 * DAY)
    converting = copy(settings, walk).with_name(".4567cdef.mp3")
    converting.write_bytes(b"still being written")

    tidy(michael, settings)

    assert not old.exists()
    assert converting.exists()
    assert copy(settings, walk).exists()


def test_a_size_cap_removes_the_copies_used_least_recently(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    first, second, third = songs(michael, make_audio, "One", "Two", "Three")
    used(copy(settings, first), 3 * DAY)
    used(copy(settings, second), 2 * DAY)
    used(copy(settings, third), 1 * DAY)
    play(michael, make_key(michael), first)  # in use again: the newest now
    sizes = {n: copy(settings, n).stat().st_size for n in (first, second, third)}
    capped = dataclasses.replace(
        settings, transcode_cache_max_bytes=sizes[first] + sizes[third]
    )

    tidied = tidy(michael, capped)

    assert files_under(settings.transcode_cache) == sorted(
        [f"mp3-64/{first}.mp3", f"mp3-64/{third}.mp3"]
    )
    assert (tidied.removed, tidied.freed) == (1, sizes[second])


def test_within_the_cap_nothing_is_removed_however_old(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    ids = songs(michael, make_audio, "One", "Two")
    for track_id in ids:
        used(copy(settings, track_id), 365 * DAY)

    assert tidy(michael, settings).removed == 0
    assert len(files_under(settings.transcode_cache)) == 2


def test_serving_a_copy_from_the_cache_keeps_its_modified_time(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    [walk] = songs(michael, make_audio, "Walk of Life")
    used(copy(settings, walk), DAY)
    before = copy(settings, walk).stat()

    play(michael, make_key(michael), walk)

    after = copy(settings, walk).stat()
    assert after.st_mtime_ns == before.st_mtime_ns  # the copy wasn't made again
    assert after.st_atime > before.st_atime + DAY / 2  # but it was used


def test_the_app_tidies_the_cache_when_it_starts(settings: Settings) -> None:
    orphan = settings.transcode_cache / "flac" / "999.flac"
    orphan.parent.mkdir(parents=True)
    orphan.write_bytes(b"x")
    nightly = dataclasses.replace(settings, nightly_backup=True)

    with TestClient(create_app(nightly), base_url=BASE_URL):
        for _ in range(50):
            if not orphan.exists():
                break
            time.sleep(0.1)

    assert not orphan.exists()


def test_the_cli_clears_the_cache_and_songs_are_converted_again(
    michael: TestClient, make_audio: AudioFactory, settings_env: Settings
) -> None:
    ids = songs(michael, make_audio, "One", "Two")
    size = sum(copy(settings_env, n).stat().st_size for n in ids)

    result = runner.invoke(app, ["clear-transcode-cache"])

    assert result.exit_code == 0, result.output
    assert f"Cleared the transcode cache: 2 copies, {size / 1e6:.1f} MB" in (
        result.output
    )
    assert files_under(settings_env.transcode_cache) == []
    play(michael, make_key(michael), ids[0])
    assert copy(settings_env, ids[0]).exists()


@pytest.mark.parametrize(
    ("gb", "cap"), [(None, 10e9), ("20", 20e9), ("0.5", 5e8), ("0", None)]
)
def test_the_cap_is_10_gb_unless_set_in_gigabytes_or_off(
    monkeypatch: pytest.MonkeyPatch, gb: str | None, cap: float | None
) -> None:
    if gb:
        monkeypatch.setenv(ENV_PREFIX + "TRANSCODE_CACHE_MAX_GB", gb)

    assert Settings.from_env().transcode_cache_max_bytes == cap
