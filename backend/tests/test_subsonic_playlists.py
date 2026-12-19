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

from songelier.music import playlists as music_playlists
from songelier.subsonic import protocol

SO_FAR_AWAY = {**WALK_OF_LIFE, "title": "So Far Away", "tracknumber": "1/9"}
MONEY = {**WALK_OF_LIFE, "title": "Money for Nothing", "tracknumber": "2/9"}


@pytest.fixture
def songs(miles: TestClient, make_audio: AudioFactory) -> dict[str, int]:
    """Three songs in the Collection and Miles's Library, by title."""
    return add_songs(
        miles,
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
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(
        miles,
        "Drive",
        songs["Walk of Life"],
        songs["So Far Away"],
        songs["Walk of Life"],
    )
    web_playlist(miles, "Empty")
    key = make_key(miles)

    listed = call(miles, "getPlaylists", apiKey=key)["playlists"]["playlist"]
    playlist = call(miles, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]

    assert [(p["name"], p["songCount"]) for p in listed] == [("Drive", 3), ("Empty", 0)]
    assert listed[0]["owner"] == "miles"
    assert listed[0]["id"] == f"pl-{drive}"
    assert [e["title"] for e in playlist["entry"]] == [
        "Walk of Life",
        "So Far Away",
        "Walk of Life",
    ]
    assert playlist["duration"] == 3


def test_making_a_playlist_on_the_phone_shows_in_the_web_app(
    miles: TestClient, songs: dict[str, int]
) -> None:
    key = make_key(miles)
    walk, money = f"tr-{songs['Walk of Life']}", f"tr-{songs['Money for Nothing']}"

    made = ok(
        miles, "createPlaylist", apiKey=key, name="Road", songId=[walk, money, walk]
    )

    number = int(made["playlist"]["id"].removeprefix("pl-"))
    assert as_seen(miles, number) == (
        "Road",
        ["Walk of Life", "Money for Nothing", "Walk of Life"],
    )


def test_create_with_a_playlist_id_replaces_its_songs(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(miles, "Drive", songs["Walk of Life"], songs["So Far Away"])

    ok(
        miles,
        "createPlaylist",
        apiKey=make_key(miles),
        playlistId=f"pl-{drive}",
        songId=f"tr-{songs['Money for Nothing']}",
    )

    assert as_seen(miles, drive) == ("Drive", ["Money for Nothing"])


def test_updating_a_playlist_renames_removes_and_adds(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(
        miles,
        "Drive",
        songs["Walk of Life"],
        songs["So Far Away"],
        songs["Walk of Life"],
    )
    key = make_key(miles)
    before = call(miles, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]

    ok(
        miles,
        "updatePlaylist",
        apiKey=key,
        playlistId=f"pl-{drive}",
        name="Night Drive",
        songIndexToRemove=["0", "2"],
        songIdToAdd=f"tr-{songs['Money for Nothing']}",
    )

    assert as_seen(miles, drive) == (
        "Night Drive",
        ["So Far Away", "Money for Nothing"],
    )
    after = call(miles, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]
    assert after["changed"] >= before["changed"]


def test_web_changes_show_in_the_phone_app(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(miles, "Drive", songs["Walk of Life"])
    key = make_key(miles)

    miles.patch(f"/api/playlists/{drive}", json={"name": "Commute"})
    miles.post(
        f"/api/playlists/{drive}/add", json={"track_ids": [songs["So Far Away"]]}
    )

    playlist = call(miles, "getPlaylist", apiKey=key, id=f"pl-{drive}")["playlist"]
    assert playlist["name"] == "Commute"
    assert [e["title"] for e in playlist["entry"]] == ["Walk of Life", "So Far Away"]


def test_deleting_a_playlist_keeps_its_songs_in_my_library(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(miles, "Drive", songs["Walk of Life"])

    ok(miles, "deletePlaylist", apiKey=make_key(miles), id=f"pl-{drive}")

    assert miles.get(f"/api/playlists/{drive}").status_code == 404
    assert len(library(miles)["tracks"]) == 3


def test_songs_added_from_the_collection_land_in_my_library(
    miles: TestClient, songs: dict[str, int]
) -> None:
    maud = other_device(miles, "maud")

    ok(
        maud,
        "createPlaylist",
        apiKey=make_key(maud, "Maud's iPad"),
        name="Hers",
        songId=f"tr-{songs['So Far Away']}",
    )

    assert [t["title"] for t in library(maud)["tracks"]] == ["So Far Away"]


def test_other_members_playlists_cant_be_read_or_changed(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(miles, "Drive", songs["Walk of Life"])
    maud = other_device(miles, "maud")
    hers = make_key(maud, "Maud's iPad")
    theirs = f"pl-{drive}"

    assert call(maud, "getPlaylists", apiKey=hers)["playlists"] == {"playlist": []}
    assert failure(maud, "getPlaylists", apiKey=hers, username="miles")["code"] == 50
    for method, params in [
        ("getPlaylist", {"id": theirs}),
        ("updatePlaylist", {"playlistId": theirs, "name": "Mine now"}),
        (
            "createPlaylist",
            {"playlistId": theirs, "songId": f"tr-{songs['Money for Nothing']}"},
        ),
        ("deletePlaylist", {"id": theirs}),
    ]:
        assert failure(maud, method, apiKey=hers, **params)["code"] == 70, method
    assert as_seen(miles, drive) == ("Drive", ["Walk of Life"])


def test_a_playlists_name_is_no_longer_than_in_the_web_app(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(miles, "Drive", songs["Walk of Life"])
    key = make_key(miles)
    long = "x" * 201

    for method, params in (
        ("createPlaylist", {}),
        ("createPlaylist", {"playlistId": f"pl-{drive}"}),
        ("updatePlaylist", {"playlistId": f"pl-{drive}"}),
    ):
        error = failure(miles, method, apiKey=key, name=long, **params)
        assert error["message"] == "That name is too long: 200 characters at most."

    assert as_seen(miles, drive) == ("Drive", ["Walk of Life"])
    listed = call(miles, "getPlaylists", apiKey=key)["playlists"]["playlist"]
    assert [p["name"] for p in listed] == ["Drive"]
    call(miles, "createPlaylist", apiKey=key, name=long[1:])


def test_wrong_playlist_changes_change_nothing(
    miles: TestClient, songs: dict[str, int]
) -> None:
    drive = web_playlist(miles, "Drive", songs["Walk of Life"])
    key = make_key(miles)
    walk = f"tr-{songs['Walk of Life']}"

    assert failure(miles, "createPlaylist", apiKey=key)["code"] == 10
    assert (
        failure(miles, "createPlaylist", apiKey=key, name="X", songId="tr-999")["code"]
        == 70
    )
    wrong = {"playlistId": f"pl-{drive}", "songIndexToRemove": "1", "songIdToAdd": walk}
    assert failure(miles, "updatePlaylist", apiKey=key, **wrong)["code"] == 0
    assert failure(miles, "getPlaylist", apiKey=key, id="pl-999")["code"] == 70

    listed = call(miles, "getPlaylists", apiKey=key)["playlists"]["playlist"]
    assert [p["name"] for p in listed] == ["Drive"]
    assert as_seen(miles, drive) == ("Drive", ["Walk of Life"])


def test_a_phone_app_names_only_so_many_songs_at_once(
    miles: TestClient, songs: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """As in the web app (#61): a call names at most so many songs, and a
    Playlist holds at most so many."""
    key = make_key(miles)
    walk = f"tr-{songs['Walk of Life']}"
    monkeypatch.setattr(protocol, "MOST_AT_ONCE", 2)
    error = failure(miles, "createPlaylist", apiKey=key, name="Long", songId=[walk] * 3)
    assert error == {"code": 0, "message": "At most 2 at a time."}

    monkeypatch.setattr(music_playlists, "LONGEST_PLAYLIST", 1)
    drive = web_playlist(miles, "Drive", songs["Walk of Life"])
    error = failure(
        miles, "updatePlaylist", apiKey=key, playlistId=f"pl-{drive}", songIdToAdd=walk
    )

    assert error["code"] == 0
    assert "at most 1 songs" in error["message"]
    assert as_seen(miles, drive) == ("Drive", ["Walk of Life"])
    assert [p["name"] for p in miles.get("/api/playlists").json()["playlists"]] == [
        "Drive"
    ]
