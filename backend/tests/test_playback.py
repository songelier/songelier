"""The HTTP API seam: streaming Tracks and counting plays."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox_ids,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient

from songelier.settings import Settings


def walk_of_life(client: TestClient, make_audio: AudioFactory) -> int:
    """Import Walk of Life into the Collection and return its Track id."""
    upload(client, make_audio("mp3", **WALK_OF_LIFE))
    add_all(client)
    return library(client)["tracks"][0]["id"]


def original(settings: Settings) -> bytes:
    (path,) = files_under(settings.music_root)
    return (settings.music_root / path).read_bytes()


def test_a_track_streams_whole_with_its_audio_type(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = walk_of_life(michael, make_audio)

    response = michael.get(f"/api/tracks/{track_id}/stream")

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.content == original(settings)


def test_a_range_request_gets_just_those_bytes_so_seeking_works(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    track_id = walk_of_life(michael, make_audio)
    data = original(settings)

    response = michael.get(
        f"/api/tracks/{track_id}/stream", headers={"Range": "bytes=100-199"}
    )

    assert response.status_code == 206
    assert response.headers["content-range"] == f"bytes 100-199/{len(data)}"
    assert response.content == data[100:200]

    tail = michael.get(f"/api/tracks/{track_id}/stream", headers={"Range": "bytes=-50"})
    assert tail.status_code == 206
    assert tail.content == data[-50:]


def test_any_member_can_stream_any_collection_track(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    track_id = walk_of_life(michael, make_audio)
    mette = other_device(michael, "mette")  # Walk of Life is not in her Library

    assert mette.get(f"/api/tracks/{track_id}/stream").status_code == 200


def test_a_member_plays_songs_in_their_own_inbox(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    (in_inbox,) = inbox_ids(michael)

    response = michael.get(f"/api/tracks/{in_inbox}/stream")

    assert response.status_code == 200
    (path,) = files_under(settings.inbox_dir)
    assert response.content == (settings.inbox_dir / path).read_bytes()


def test_nobody_else_plays_an_inbox_song(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    (in_inbox,) = inbox_ids(michael)
    mette = other_device(michael, "mette")

    for client, track_id in ((mette, in_inbox), (michael, 9999)):
        response = client.get(f"/api/tracks/{track_id}/stream")
        assert response.status_code == 404
        assert response.json() == {"detail": "Not in the Collection."}
    assert mette.get("/api/tracks", params={"ids": [in_inbox]}).json() == {"tracks": []}


def test_playing_to_the_end_counts_a_play_for_me_only(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    track_id = walk_of_life(michael, make_audio)
    mette = other_device(michael, "mette")
    mette.post("/api/library/add", json={"track_ids": [track_id]})

    first = michael.post(f"/api/library/{track_id}/plays")
    second = michael.post(f"/api/library/{track_id}/plays")

    assert first.status_code == 200
    assert second.json()["plays"] == 2
    assert second.json()["last_played"] is not None
    (mine,) = library(michael)["tracks"]
    assert mine["plays"] == 2
    (hers,) = library(mette)["tracks"]
    assert hers["plays"] == 0


def test_plays_of_tracks_outside_my_library_are_not_counted(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    track_id = walk_of_life(michael, make_audio)
    mette = other_device(michael, "mette")

    response = mette.post(f"/api/library/{track_id}/plays")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not in your Library."}
    assert library(mette)["total"] == 0
