"""The HTTP API seam: what the player needs to queue a whole list."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    add_songs,
    inbox_ids,
    other_device,
    upload,
)
from fastapi.testclient import TestClient


def brothers_in_arms(client: TestClient, make_audio: AudioFactory) -> dict[str, int]:
    """Three songs in the Collection and the importer's Library, by title."""
    return add_songs(
        client,
        *(
            make_audio("mp3", **{**WALK_OF_LIFE, "title": title, "tracknumber": n})
            for n, title in (("1", "So Far Away"), ("2", "Money for Nothing"))
        ),
        make_audio("mp3", **WALK_OF_LIFE),
    )


def ids(client: TestClient, path: str, **params: object) -> list[int]:
    response = client.get(path, params=params)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return response.json()["ids"]


def test_a_list_gives_all_its_track_ids_in_the_chosen_order(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(miles, make_audio)
    in_album_order = [songs["So Far Away"], songs["Money for Nothing"]]
    in_album_order.append(songs["Walk of Life"])

    assert ids(miles, "/api/library/ids") == in_album_order
    assert ids(miles, "/api/library/ids", sort="title") == [
        songs["Money for Nothing"],
        songs["So Far Away"],
        songs["Walk of Life"],
    ]
    assert ids(miles, "/api/collection/ids", sort="title", descending=True) == [
        songs["Walk of Life"],
        songs["So Far Away"],
        songs["Money for Nothing"],
    ]


def test_list_ids_are_per_member_and_never_include_inbox_tracks(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(miles, make_audio)
    upload(miles, make_audio("mp3", title="Still in my Inbox"))
    maud = other_device(miles, "maud")
    maud.post("/api/library/add", json={"track_ids": [songs["Walk of Life"]]})

    assert ids(maud, "/api/library/ids") == [songs["Walk of Life"]]
    assert sorted(ids(maud, "/api/collection/ids")) == sorted(songs.values())


def test_tracks_are_looked_up_by_id_in_the_order_asked(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(miles, make_audio)
    upload(miles, make_audio("mp3", title="Still in my Inbox"))
    (in_inbox,) = inbox_ids(miles)
    wanted = [songs["Walk of Life"], in_inbox, 9999, songs["So Far Away"]]

    response = miles.get("/api/tracks", params={"ids": wanted})

    assert response.status_code == 200
    tracks = response.json()["tracks"]
    # My own Inbox's songs too, as they play from there; unknown ids are left out.
    assert [t["title"] for t in tracks] == [
        "Walk of Life",
        "Still in my Inbox",
        "So Far Away",
    ]
    assert tracks[0]["in_library"] is True
    assert tracks[0]["artist"] == "Dire Straits"
    assert [t["in_inbox"] for t in tracks] == [False, True, False]


def test_list_ids_sort_by_who_imported(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", title="Miles's"))
    add_all(miles)
    maud = other_device(miles, "maud")
    upload(maud, make_audio("mp3", title="Maud's"))
    add_all(maud)
    by_title = {
        t["title"]: t["id"] for t in maud.get("/api/collection").json()["tracks"]
    }

    assert ids(maud, "/api/collection/ids", sort="imported_by") == [
        by_title["Maud's"],
        by_title["Miles's"],
    ]
