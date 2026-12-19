"""The HTTP API seam: an Admin deleting songs from the Collection, after a
preview of whose Libraries and Playlists hold them."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_songs,
    files_under,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient

from songelier.settings import Settings


def collection_ids(client: TestClient) -> dict[str, int]:
    return {t["title"]: t["id"] for t in client.get("/api/collection").json()["tracks"]}


def album(client: TestClient, make_audio: AudioFactory) -> dict[str, int]:
    """Brothers in Arms, two songs (one ALAC), added by miles."""
    return add_songs(
        client,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("alac", **{**WALK_OF_LIFE, "title": "Ride", "tracknumber": "4"}),
    )


def test_the_preview_names_whose_libraries_and_playlists_hold_the_songs(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    ids = album(miles, make_audio)
    maud = other_device(miles, "maud")
    maud.post("/api/library/add", json={"track_ids": [ids["Ride"]]})
    maud.post("/api/playlists", json={"name": "Hers", "track_ids": [ids["Ride"]]})
    miles.post("/api/playlists", json={"name": "One", "track_ids": [ids["Ride"]]})
    miles.post("/api/playlists", json={"name": "Two", "track_ids": list(ids.values())})
    miles.post("/api/playlists", json={"name": "Three"})

    response = miles.post(
        "/api/collection/delete/preview", json={"track_ids": list(ids.values())}
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "songs": 2,
        "members": [
            {"username": "maud", "songs": 1, "playlists": 1},
            {"username": "miles", "songs": 2, "playlists": 2},
        ],
    }


def test_deleting_removes_the_file_entries_search_and_cached_flac(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    ids = album(miles, make_audio)
    ride = ids["Ride"]
    assert miles.get(f"/api/tracks/{ride}/stream").status_code == 200  # cached
    assert files_under(settings.transcode_cache) == [f"flac/{ride}.flac"]
    playlist = miles.post(
        "/api/playlists", json={"name": "Mix", "track_ids": [ride, ids["Walk of Life"]]}
    ).json()
    files_before = files_under(settings.music_root)

    response = miles.post(
        "/api/collection/delete", json={"track_ids": [ride], "confirm": True}
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 1}
    assert collection_ids(miles) == {"Walk of Life": ids["Walk of Life"]}
    assert [t["title"] for t in library(miles)["tracks"]] == ["Walk of Life"]
    after = miles.get(f"/api/playlists/{playlist['id']}").json()
    assert [e["title"] for e in after["entries"]] == ["Walk of Life"]
    assert miles.get("/api/collection", params={"q": "ride"}).json()["total"] == 0
    assert files_under(settings.transcode_cache) == []
    (gone,) = set(files_before) - set(files_under(settings.music_root))
    assert gone.endswith("04 Ride.m4a")
    assert miles.get(f"/api/tracks/{ride}/stream").status_code == 404


def test_deleting_a_whole_album_leaves_no_empty_folders(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    ids = album(miles, make_audio)
    (settings.music_root / "Dire Straits" / "Brothers in Arms" / ".DS_Store").touch()

    response = miles.post(
        "/api/collection/delete",
        json={"track_ids": list(ids.values()), "confirm": True},
    )

    assert response.json() == {"deleted": 2}
    assert files_under(settings.music_root) == []
    assert list(settings.music_root.iterdir()) == []


def test_deleting_needs_confirming(miles: TestClient, make_audio: AudioFactory) -> None:
    ids = album(miles, make_audio)

    for body in (
        {"track_ids": [ids["Ride"]]},
        {"track_ids": [ids["Ride"]], "confirm": False},
    ):
        response = miles.post("/api/collection/delete", json=body)
        assert response.status_code == 400
        assert response.json()["detail"] == "Confirm the deletion first."

    assert len(collection_ids(miles)) == 2


def test_only_admins_delete(miles: TestClient, make_audio: AudioFactory) -> None:
    ids = album(miles, make_audio)
    maud = other_device(miles, "maud")
    body = {"track_ids": [ids["Ride"]], "confirm": True}

    for response in (
        maud.post("/api/collection/delete/preview", json=body),
        maud.post("/api/collection/delete", json=body),
    ):
        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Only Admins can delete songs from the Collection."
        )
    assert len(collection_ids(miles)) == 2


def test_only_collection_songs_are_deleted(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    in_inbox = miles.get("/api/inbox").json()["albums"][0]["tracks"][0]["id"]

    for track_id in (in_inbox, 99999):
        response = miles.post(
            "/api/collection/delete", json={"track_ids": [track_id], "confirm": True}
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "Not in the Collection."
    assert len(files_under(settings.inbox_dir)) == 1
