"""The OpenSubsonic seam: Playlists from a phone app, checked through the web
API, where the Member sees them, and the other way round.

Every JSON answer is checked against the pinned OpenSubsonic schema.
"""

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_songs,
    library,
    other_device,
)
from fastapi.testclient import TestClient
from subsonic_schema import call, failure, make_key, ok

SO_FAR_AWAY = {**WALK_OF_LIFE, "title": "So Far Away", "tracknumber": "1/9"}
MONEY = {**WALK_OF_LIFE, "title": "Money for Nothing", "tracknumber": "2/9"}


@pytest.fixture
def songs(michael: TestClient, make_audio: AudioFactory) -> dict[str, int]:
    """Three songs in the Collection and Michael's Library, by title."""
    return add_songs(
        michael,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("mp3", **SO_FAR_AWAY),
        make_audio("mp3", **MONEY),
    )


def web_playlist(client: TestClient, name: str, *track_ids: int) -> int:
    response = client.post(
        "/api/playlists", json={"name": name, "track_ids": list(track_ids)}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def as_seen(client: TestClient, playlist_id: int) -> tuple[str, list[str]]:
    """A Playlist's name and song titles, as the web app shows it."""
    playlist = client.get(f"/api/playlists/{playlist_id}").json()
    return playlist["name"], [e["title"] for e in playlist["entries"]]


def test_a_phone_app_lists_and_plays_my_playlists(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(
        michael,
        "Drive",
        songs["Walk of Life"],
        songs["So Far Away"],
        songs["Walk of Life"],
    )
    web_playlist(michael, "Empty")
    key = make_key(michael)

    listed = call(michael, "getPlaylists", apiKey=key)["playlists"]["playlist"]
    playlist = call(michael, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]

    assert [(p["name"], p["songCount"]) for p in listed] == [("Drive", 3), ("Empty", 0)]
    assert listed[0]["owner"] == "michael"
    assert listed[0]["id"] == f"pl-{drive}"
    assert [e["title"] for e in playlist["entry"]] == [
        "Walk of Life",
        "So Far Away",
        "Walk of Life",
    ]
    assert playlist["duration"] == 3


def test_making_a_playlist_on_the_phone_shows_in_the_web_app(
    michael: TestClient, songs: dict[str, int]
) -> None:
    key = make_key(michael)
    walk, money = f"tr-{songs['Walk of Life']}", f"tr-{songs['Money for Nothing']}"

    made = ok(
        michael, "createPlaylist", apiKey=key, name="Road", songId=[walk, money, walk]
    )

    number = int(made["playlist"]["id"].removeprefix("pl-"))
    assert as_seen(michael, number) == (
        "Road",
        ["Walk of Life", "Money for Nothing", "Walk of Life"],
    )


def test_create_with_a_playlist_id_replaces_its_songs(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(michael, "Drive", songs["Walk of Life"], songs["So Far Away"])

    ok(
        michael,
        "createPlaylist",
        apiKey=make_key(michael),
        playlistId=f"pl-{drive}",
        songId=f"tr-{songs['Money for Nothing']}",
    )

    assert as_seen(michael, drive) == ("Drive", ["Money for Nothing"])


def test_updating_a_playlist_renames_removes_and_adds(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(
        michael,
        "Drive",
        songs["Walk of Life"],
        songs["So Far Away"],
        songs["Walk of Life"],
    )
    key = make_key(michael)
    before = call(michael, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]

    ok(
        michael,
        "updatePlaylist",
        apiKey=key,
        playlistId=f"pl-{drive}",
        name="Night Drive",
        songIndexToRemove=["0", "2"],
        songIdToAdd=f"tr-{songs['Money for Nothing']}",
    )

    assert as_seen(michael, drive) == (
        "Night Drive",
        ["So Far Away", "Money for Nothing"],
    )
    after = call(michael, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]
    assert after["changed"] >= before["changed"]


def test_web_changes_show_in_the_phone_app(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(michael, "Drive", songs["Walk of Life"])
    key = make_key(michael)

    michael.patch(f"/api/playlists/{drive}", json={"name": "Commute"})
    michael.post(
        f"/api/playlists/{drive}/add", json={"track_ids": [songs["So Far Away"]]}
    )

    playlist = call(michael, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]
    assert playlist["name"] == "Commute"
    assert [e["title"] for e in playlist["entry"]] == ["Walk of Life", "So Far Away"]


def test_deleting_a_playlist_keeps_its_songs_in_my_library(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(michael, "Drive", songs["Walk of Life"])

    ok(michael, "deletePlaylist", apiKey=make_key(michael), id=f"pl-{drive}")

    assert michael.get(f"/api/playlists/{drive}").status_code == 404
    assert len(library(michael)["tracks"]) == 3


def test_songs_added_from_the_collection_land_in_my_library(
    michael: TestClient, songs: dict[str, int]
) -> None:
    mette = other_device(michael, "mette")

    ok(
        mette,
        "createPlaylist",
        apiKey=make_key(mette, "Mette's iPad"),
        name="Hers",
        songId=f"tr-{songs['So Far Away']}",
    )

    assert [t["title"] for t in library(mette)["tracks"]] == ["So Far Away"]


def test_other_members_playlists_cant_be_read_or_changed(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(michael, "Drive", songs["Walk of Life"])
    mette = other_device(michael, "mette")
    hers = make_key(mette, "Mette's iPad")
    theirs = f"pl-{drive}"

    assert call(mette, "getPlaylists", apiKey=hers)["playlists"] == {"playlist": []}
    assert failure(mette, "getPlaylists", apiKey=hers, username="michael")["code"] == 50
    for method, params in [
        ("getPlaylist", {"id": theirs}),
        ("updatePlaylist", {"playlistId": theirs, "name": "Mine now"}),
        (
            "createPlaylist",
            {"playlistId": theirs, "songId": f"tr-{songs['Money for Nothing']}"},
        ),
        ("deletePlaylist", {"id": theirs}),
    ]:
        assert failure(mette, method, apiKey=hers, **params)["code"] == 70, method
    assert as_seen(michael, drive) == ("Drive", ["Walk of Life"])


def test_a_playlists_name_is_no_longer_than_in_the_web_app(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(michael, "Drive", songs["Walk of Life"])
    key = make_key(michael)
    long = "x" * 201

    for method, params in (
        ("createPlaylist", {}),
        ("createPlaylist", {"playlistId": f"pl-{drive}"}),
        ("updatePlaylist", {"playlistId": f"pl-{drive}"}),
    ):
        error = failure(michael, method, apiKey=key, name=long, **params)
        assert error["message"] == "That name is too long: 200 characters at most."

    assert as_seen(michael, drive) == ("Drive", ["Walk of Life"])
    listed = call(michael, "getPlaylists", apiKey=key)["playlists"]["playlist"]
    assert [p["name"] for p in listed] == ["Drive"]
    call(michael, "createPlaylist", apiKey=key, name=long[1:])


def test_wrong_playlist_changes_change_nothing(
    michael: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(michael, "Drive", songs["Walk of Life"])
    key = make_key(michael)
    walk = f"tr-{songs['Walk of Life']}"

    assert failure(michael, "createPlaylist", apiKey=key)["code"] == 10
    assert (
        failure(michael, "createPlaylist", apiKey=key, name="X", songId="tr-999")[
            "code"
        ]
        == 70
    )
    wrong = {"playlistId": f"pl-{drive}", "songIndexToRemove": "1", "songIdToAdd": walk}
    assert failure(michael, "updatePlaylist", apiKey=key, **wrong)["code"] == 0
    assert failure(michael, "getPlaylist", apiKey=key, id="pl-999")["code"] == 70

    listed = call(michael, "getPlaylists", apiKey=key)["playlists"]["playlist"]
    assert [p["name"] for p in listed] == ["Drive"]
    assert as_seen(michael, drive) == ("Drive", ["Walk of Life"])
