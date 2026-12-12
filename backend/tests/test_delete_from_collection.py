"""The HTTP API seam: an Admin deleting songs from the Collection, after a
preview of whose Libraries and Playlists hold them."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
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
    """Brothers in Arms, two songs (one ALAC), added by michael."""
    upload(
        client,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("alac", **{**WALK_OF_LIFE, "title": "Ride", "tracknumber": "4"}),
    )
    add_all(client)
    return collection_ids(client)


def test_the_preview_names_whose_libraries_and_playlists_hold_the_songs(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    ids = album(michael, make_audio)
    mette = other_device(michael, "mette")
    mette.post("/api/library/add", json={"track_ids": [ids["Ride"]]})
    mette.post("/api/playlists", json={"name": "Hers", "track_ids": [ids["Ride"]]})
    michael.post("/api/playlists", json={"name": "One", "track_ids": [ids["Ride"]]})
    michael.post(
        "/api/playlists", json={"name": "Two", "track_ids": list(ids.values())}
    )
    michael.post("/api/playlists", json={"name": "Three"})

    response = michael.post(
        "/api/collection/delete/preview", json={"track_ids": list(ids.values())}
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "songs": 2,
        "members": [
            {"username": "mette", "songs": 1, "playlists": 1},
            {"username": "michael", "songs": 2, "playlists": 2},
        ],
    }


def test_deleting_removes_the_file_entries_search_and_cached_flac(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    ids = album(michael, make_audio)
    ride = ids["Ride"]
    assert michael.get(f"/api/tracks/{ride}/stream").status_code == 200  # cached
    assert files_under(settings.transcode_cache) == [f"flac/{ride}.flac"]
    playlist = michael.post(
        "/api/playlists", json={"name": "Mix", "track_ids": [ride, ids["Walk of Life"]]}
    ).json()
    files_before = files_under(settings.music_root)

    response = michael.post(
        "/api/collection/delete", json={"track_ids": [ride], "confirm": True}
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": 1}
    assert collection_ids(michael) == {"Walk of Life": ids["Walk of Life"]}
    assert [t["title"] for t in library(michael)["tracks"]] == ["Walk of Life"]
    after = michael.get(f"/api/playlists/{playlist['id']}").json()
    assert [e["title"] for e in after["entries"]] == ["Walk of Life"]
    assert michael.get("/api/collection", params={"q": "ride"}).json()["total"] == 0
    assert files_under(settings.transcode_cache) == []
    (gone,) = set(files_before) - set(files_under(settings.music_root))
    assert gone.endswith("04 Ride.m4a")
    assert michael.get(f"/api/tracks/{ride}/stream").status_code == 404


def test_deleting_a_whole_album_leaves_no_empty_folders(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    ids = album(michael, make_audio)
    (settings.music_root / "Dire Straits" / "Brothers in Arms" / ".DS_Store").touch()

    response = michael.post(
        "/api/collection/delete",
        json={"track_ids": list(ids.values()), "confirm": True},
    )

    assert response.json() == {"deleted": 2}
    assert files_under(settings.music_root) == []
    assert list(settings.music_root.iterdir()) == []


def test_deleting_needs_confirming(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    ids = album(michael, make_audio)

    for body in (
        {"track_ids": [ids["Ride"]]},
        {"track_ids": [ids["Ride"]], "confirm": False},
    ):
        response = michael.post("/api/collection/delete", json=body)
        assert response.status_code == 400
        assert response.json()["detail"] == "Confirm the deletion first."

    assert len(collection_ids(michael)) == 2


def test_only_admins_delete(michael: TestClient, make_audio: AudioFactory) -> None:
    ids = album(michael, make_audio)
    mette = other_device(michael, "mette")
    body = {"track_ids": [ids["Ride"]], "confirm": True}

    for response in (
        mette.post("/api/collection/delete/preview", json=body),
        mette.post("/api/collection/delete", json=body),
    ):
        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Only Admins can delete songs from the Collection."
        )
    assert len(collection_ids(michael)) == 2


def test_only_collection_songs_are_deleted(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    in_inbox = michael.get("/api/inbox").json()["albums"][0]["tracks"][0]["id"]

    for track_id in (in_inbox, 99999):
        response = michael.post(
            "/api/collection/delete", json={"track_ids": [track_id], "confirm": True}
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "Not in the Collection."
    assert len(files_under(settings.inbox_dir)) == 1
