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
    michael: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(michael, make_audio)
    in_album_order = [songs["So Far Away"], songs["Money for Nothing"]]
    in_album_order.append(songs["Walk of Life"])

    assert ids(michael, "/api/library/ids") == in_album_order
    assert ids(michael, "/api/library/ids", sort="title") == [
        songs["Money for Nothing"],
        songs["So Far Away"],
        songs["Walk of Life"],
    ]
    assert ids(michael, "/api/collection/ids", sort="title", descending=True) == [
        songs["Walk of Life"],
        songs["So Far Away"],
        songs["Money for Nothing"],
    ]


def test_list_ids_are_per_member_and_never_include_inbox_tracks(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(michael, make_audio)
    upload(michael, make_audio("mp3", title="Still in my Inbox"))
    mette = other_device(michael, "mette")
    mette.post("/api/library/add", json={"track_ids": [songs["Walk of Life"]]})

    assert ids(mette, "/api/library/ids") == [songs["Walk of Life"]]
    assert sorted(ids(mette, "/api/collection/ids")) == sorted(songs.values())


def test_tracks_are_looked_up_by_id_in_the_order_asked(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(michael, make_audio)
    upload(michael, make_audio("mp3", title="Still in my Inbox"))
    (in_inbox,) = inbox_ids(michael)
    wanted = [songs["Walk of Life"], in_inbox, 9999, songs["So Far Away"]]

    response = michael.get("/api/tracks", params={"ids": wanted})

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
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", title="Michael's"))
    add_all(michael)
    mette = other_device(michael, "mette")
    upload(mette, make_audio("mp3", title="Mette's"))
    add_all(mette)
    by_title = {
        t["title"]: t["id"] for t in mette.get("/api/collection").json()["tracks"]
    }

    assert ids(mette, "/api/collection/ids", sort="imported_by") == [
        by_title["Mette's"],
        by_title["Michael's"],
    ]
