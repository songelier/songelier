"""The OpenSubsonic seam: smaller streams for a phone on mobile data,
converted on first play, kept in the transcode cache and reused."""

import pytest
from conftest import WALK_OF_LIFE, AudioFactory, add_all, files_under, library, upload
from fastapi.testclient import TestClient
from mutagen.mp3 import MP3, MPEGInfo
from mutagen.mp4 import MP4
from mutagen.oggopus import OggOpus, OggOpusInfo
from subsonic_schema import failure, make_key

from songelier.settings import Settings


def add_song(michael: TestClient, make_audio: AudioFactory, fmt: str) -> tuple:
    upload(michael, make_audio(fmt, seconds=3.0, **WALK_OF_LIFE))
    add_all(michael)
    number = library(michael)["tracks"][0]["id"]
    return number, {"apiKey": make_key(michael), "id": f"tr-{number}"}


@pytest.fixture
def song(michael: TestClient, make_audio: AudioFactory) -> tuple:
    """One song in the Collection, as FLAC of about 144 kbps: its id and the
    phone's parameters."""
    return add_song(michael, make_audio, "flac")


def cached(settings: Settings) -> list[str]:
    return files_under(settings.transcode_cache)


def original(settings: Settings) -> bytes:
    (path,) = files_under(settings.music_root)
    return (settings.music_root / path).read_bytes()


def test_a_lower_bitrate_is_converted_and_kept(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    number, phone = song
    before = original(settings)

    response = michael.get("/rest/stream", params={**phone, "maxBitRate": "64"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert cached(settings) == [f"mp3-64/{number}.mp3"]
    copy = settings.transcode_cache / "mp3-64" / f"{number}.mp3"
    info = MP3(copy).info
    assert isinstance(info, MPEGInfo)
    assert abs(info.length - 3.0) < 0.2
    assert 60 < copy.stat().st_size * 8 / 1000 / info.length < 70  # kbps
    assert response.content == copy.read_bytes()
    assert original(settings) == before  # the music folder is untouched


def test_later_plays_reuse_the_copy_with_seeking(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    number, phone = song
    michael.get("/rest/stream", params={**phone, "maxBitRate": "64"})
    copy = settings.transcode_cache / "mp3-64" / f"{number}.mp3"
    made_at = copy.stat().st_mtime_ns

    response = michael.get(
        "/rest/stream",
        params={**phone, "maxBitRate": "64"},
        headers={"Range": "bytes=0-99"},
    )

    assert response.status_code == 206
    assert response.content == copy.read_bytes()[:100]
    assert copy.stat().st_mtime_ns == made_at  # not converted again


def test_bitrates_are_rounded_down_to_a_standard_one(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    number, phone = song

    michael.get("/rest/stream", params={**phone, "maxBitRate": "100"})

    assert cached(settings) == [f"mp3-96/{number}.mp3"]


def test_another_format_is_converted_to(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    number, phone = song

    opus = michael.get(
        "/rest/stream", params={**phone, "format": "opus", "maxBitRate": "96"}
    )
    aac = michael.get(
        "/rest/stream", params={**phone, "format": "aac", "maxBitRate": "64"}
    )

    assert opus.headers["content-type"] == "audio/ogg"
    assert aac.headers["content-type"] == "audio/mp4"
    assert cached(settings) == [f"aac-64/{number}.m4a", f"opus-96/{number}.opus"]
    opus_info = OggOpus(settings.transcode_cache / "opus-96" / f"{number}.opus").info
    assert isinstance(opus_info, OggOpusInfo)
    assert opus_info.length > 2.8
    assert (
        MP4(settings.transcode_cache / "aac-64" / f"{number}.m4a").info.codec
        == "mp4a.40.2"
    )


@pytest.mark.parametrize(
    "asked",
    [
        {},
        {"maxBitRate": "0"},
        {"maxBitRate": "320"},  # more than the original has
        {"format": "flac"},  # what it already is, and not offered anyway
        {"format": "raw", "maxBitRate": "64"},
        {"format": "wav"},  # not a format offered
    ],
)
def test_otherwise_the_original_is_served(
    michael: TestClient, song: tuple, settings: Settings, asked: dict[str, str]
) -> None:
    _, phone = song

    response = michael.get("/rest/stream", params={**phone, **asked})

    assert response.status_code == 200
    assert response.content == original(settings)
    assert cached(settings) == []


def test_the_format_it_already_has_is_served_as_it_is(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    _, phone = add_song(michael, make_audio, "mp3")

    response = michael.get("/rest/stream", params={**phone, "format": "mp3"})

    assert response.content == original(settings)
    assert cached(settings) == []


def test_a_download_for_offline_is_always_the_original(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    _, phone = song

    response = michael.get("/rest/download", params={**phone, "maxBitRate": "64"})

    assert response.content == original(settings)
    assert cached(settings) == []


def test_deleting_a_track_deletes_its_copies(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    number, phone = song
    michael.get("/rest/stream", params={**phone, "maxBitRate": "64"})
    michael.get("/rest/stream", params={**phone, "format": "opus"})
    assert len(cached(settings)) == 2

    response = michael.post(
        "/api/collection/delete", json={"track_ids": [number], "confirm": True}
    )

    assert response.status_code == 200, response.text
    assert cached(settings) == []


def test_a_failed_conversion_leaves_nothing_half_written(
    michael: TestClient, song: tuple, settings: Settings
) -> None:
    _, phone = song
    (path,) = files_under(settings.music_root)
    (settings.music_root / path).write_bytes(b"not audio any more" * 1000)

    error = failure(michael, "stream", **phone, format="opus")

    assert error == {"code": 0, "message": "Couldn't convert this song."}
    assert cached(settings) == []
