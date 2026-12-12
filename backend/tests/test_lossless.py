"""The HTTP API seam: Apple Lossless plays in every browser as cached FLAC."""

import shutil

from conftest import WALK_OF_LIFE, AudioFactory, add_all, library, upload
from fastapi.testclient import TestClient
from mutagen.flac import FLAC

from songelier.settings import Settings


def import_one(client: TestClient, make_audio: AudioFactory, fmt: str) -> int:
    upload(client, make_audio(fmt, seconds=2.0, **WALK_OF_LIFE))
    add_all(client)
    return library(client)["tracks"][0]["id"]


def cached_files(settings: Settings) -> list[str]:
    root = settings.transcode_cache
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def test_alac_is_converted_to_flac_on_first_play(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = import_one(michael, make_audio, "alac")

    response = michael.get(f"/api/tracks/{track_id}/stream")

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/flac"
    assert cached_files(settings) == [f"flac/{track_id}.flac"]
    flac = FLAC(settings.transcode_cache / "flac" / f"{track_id}.flac")
    assert abs(flac.info.length - 2.0) < 0.1
    assert (
        response.content
        == (settings.transcode_cache / "flac" / f"{track_id}.flac").read_bytes()
    )


def test_later_plays_use_the_cached_flac_with_seeking(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = import_one(michael, make_audio, "alac")
    michael.get(f"/api/tracks/{track_id}/stream")
    cached = settings.transcode_cache / "flac" / f"{track_id}.flac"
    made_at = cached.stat().st_mtime_ns

    response = michael.get(
        f"/api/tracks/{track_id}/stream", headers={"Range": "bytes=0-99"}
    )

    assert response.status_code == 206
    assert response.headers["content-type"] == "audio/flac"
    assert response.content == cached.read_bytes()[:100]
    assert cached.stat().st_mtime_ns == made_at  # not converted again


def test_the_cache_can_be_wiped_and_is_rebuilt(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = import_one(michael, make_audio, "alac")
    michael.get(f"/api/tracks/{track_id}/stream")

    shutil.rmtree(settings.transcode_cache)
    response = michael.get(f"/api/tracks/{track_id}/stream")

    assert response.status_code == 200
    assert cached_files(settings) == [f"flac/{track_id}.flac"]


def test_aac_in_m4a_streams_as_the_original(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = import_one(michael, make_audio, "aac")

    response = michael.get(f"/api/tracks/{track_id}/stream")

    assert response.headers["content-type"] == "audio/mp4"
    assert cached_files(settings) == []


def test_a_failed_conversion_leaves_nothing_half_written(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = import_one(michael, make_audio, "alac")
    (original,) = [p for p in settings.music_root.rglob("*.m4a")]
    original.write_bytes(b"not audio any more")

    response = michael.get(f"/api/tracks/{track_id}/stream")

    assert response.status_code == 500
    assert response.json() == {"detail": "Couldn't convert this song for playing."}
    assert cached_files(settings) == []  # no half-written temp files either
