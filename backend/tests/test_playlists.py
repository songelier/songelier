"""The HTTP API seam: a Member's own Playlists. A Playlist only ever holds
Tracks from its Member's Library, in the order chosen, repeats allowed."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from songelier.models import Member


def songs(client: TestClient, make_audio: AudioFactory, *titles: str) -> list[int]:
    """Add songs to the Collection (and so to the client's Library), in order."""
    upload(
        client,
        *(
            make_audio("mp3", **{**WALK_OF_LIFE, "title": t, "tracknumber": str(n)})
            for n, t in enumerate(titles, start=1)
        ),
    )
    add_all(client)
    by_title = {t["title"]: t["id"] for t in library(client)["tracks"]}
    return [by_title[t] for t in titles]


def create(client: TestClient, name: str, track_ids: list[int] | None = None) -> dict:
    response = client.post(
        "/api/playlists", json={"name": name, "track_ids": track_ids or []}
    )
    assert response.status_code == 201, response.text
    return response.json()


def post(client: TestClient, url: str, body: dict) -> dict:
    response = client.post(url, json=body)
    assert response.status_code == 200, response.text
    return response.json()


def titles(playlist: dict) -> list[str]:
    return [e["title"] for e in playlist["entries"]]


def entry_ids(playlist: dict) -> list[int]:
    return [e["entry_id"] for e in playlist["entries"]]


def test_a_playlist_keeps_its_order_and_repeats(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    walk, ride, why = songs(michael, make_audio, "Walk of Life", "Ride", "Why Worry")

    playlist = create(michael, "Sunday morning", [ride, walk])
    playlist = post(
        michael, f"/api/playlists/{playlist['id']}/add", {"track_ids": [ride, why]}
    )

    assert playlist["name"] == "Sunday morning"
    assert titles(playlist) == ["Ride", "Walk of Life", "Ride", "Why Worry"]
    # Generated MP3s run a little over their second.
    assert (playlist["songs"], round(playlist["seconds"])) == (4, 4)
    # The same song twice is two entries, each with its own id.
    assert len(set(entry_ids(playlist))) == 4
    again = michael.get(f"/api/playlists/{playlist['id']}").json()
    assert again == playlist


def test_songs_can_be_added_at_a_place_and_moved(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    a, b, c, d = songs(michael, make_audio, "A", "B", "C", "D")
    playlist = create(michael, "Mix", [a, b, c])
    url = f"/api/playlists/{playlist['id']}"
    ea, eb, ec = entry_ids(playlist)

    # Dropped above B.
    playlist = post(michael, f"{url}/add", {"track_ids": [d], "before": eb})
    assert titles(playlist) == ["A", "D", "B", "C"]
    ed = entry_ids(playlist)[1]

    # Several entries move together, keeping their order, to above A.
    playlist = post(michael, f"{url}/move", {"entry_ids": [ec, ed], "before": ea})
    assert titles(playlist) == ["D", "C", "A", "B"]

    # To the end.
    playlist = post(michael, f"{url}/move", {"entry_ids": [ed], "before": None})
    assert titles(playlist) == ["C", "A", "B", "D"]

    # Dropped onto itself: the selection moves to where it is, just below.
    playlist = post(michael, f"{url}/move", {"entry_ids": [ea, eb], "before": ea})
    assert titles(playlist) == ["C", "A", "B", "D"]


def test_removing_from_a_playlist_leaves_the_library_alone(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    walk, ride = songs(michael, make_audio, "Walk of Life", "Ride")
    playlist = create(michael, "Mix", [walk, ride, walk])
    first_walk = entry_ids(playlist)[0]

    playlist = post(
        michael, f"/api/playlists/{playlist['id']}/remove", {"entry_ids": [first_walk]}
    )

    assert titles(playlist) == ["Ride", "Walk of Life"]
    assert library(michael)["total"] == 2


def test_adding_a_collection_song_adds_it_to_my_library(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    (walk,) = songs(michael, make_audio, "Walk of Life")
    mette = other_device(michael, "mette")
    assert library(mette)["total"] == 0

    playlist = create(mette, "Mette's mix", [walk])
    post(mette, f"/api/playlists/{playlist['id']}/add", {"track_ids": [walk]})

    assert [t["id"] for t in library(mette)["tracks"]] == [walk]
    # Only Collection songs: not someone's Inbox, not made-up ids.
    upload(michael, make_audio("mp3", **{**WALK_OF_LIFE, "title": "Ride"}))
    in_inbox = michael.get("/api/inbox").json()["albums"][0]["tracks"][0]["id"]
    for track_id in (in_inbox, 99999):
        response = mette.post(
            f"/api/playlists/{playlist['id']}/add", json={"track_ids": [track_id]}
        )
        assert response.status_code == 404
        assert response.json()["detail"] == "Not in the Collection."


def test_removing_a_song_from_my_library_removes_it_from_my_playlists(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    walk, ride = songs(michael, make_audio, "Walk of Life", "Ride")
    first = create(michael, "One", [walk, ride, walk])
    second = create(michael, "Two", [walk])
    mette = other_device(michael, "mette")
    hers = create(mette, "Hers", [walk])

    post(michael, "/api/library/remove", {"track_ids": [walk]})

    assert titles(michael.get(f"/api/playlists/{first['id']}").json()) == ["Ride"]
    assert titles(michael.get(f"/api/playlists/{second['id']}").json()) == []
    # Another Member's Playlists keep it: it's still in their Library.
    assert titles(mette.get(f"/api/playlists/{hers['id']}").json()) == ["Walk of Life"]


def test_playlists_are_their_members_own(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    (walk,) = songs(michael, make_audio, "Walk of Life")
    mine = create(michael, "Sunday morning", [walk])
    create(michael, "abba", [])
    mette = other_device(michael, "mette")
    create(mette, "Kitchen disco", [])

    # Listed by name, case ignored, with how many songs and how long.
    listed = michael.get("/api/playlists").json()["playlists"]
    assert [(p["name"], p["songs"], round(p["seconds"])) for p in listed] == [
        ("abba", 0, 0),
        ("Sunday morning", 1, 1),
    ]
    assert [p["name"] for p in mette.get("/api/playlists").json()["playlists"]] == [
        "Kitchen disco"
    ]
    url = f"/api/playlists/{mine['id']}"
    for response in (
        mette.get(url),
        mette.patch(url, json={"name": "Taken"}),
        mette.delete(url),
        mette.post(f"{url}/add", json={"track_ids": [walk]}),
        mette.post(f"{url}/remove", json={"entry_ids": entry_ids(mine)}),
        mette.post(f"{url}/move", json={"entry_ids": entry_ids(mine)}),
    ):
        assert response.status_code == 404
        assert response.json()["detail"] == "No such Playlist."
    assert titles(michael.get(url).json()) == ["Walk of Life"]


def test_a_playlist_is_renamed_and_deleted(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    (walk,) = songs(michael, make_audio, "Walk of Life")
    playlist = create(michael, "untitled playlist", [walk])
    url = f"/api/playlists/{playlist['id']}"

    response = michael.patch(url, json={"name": "  Road trip  "})
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Road trip"
    for bad in ("", "   ", "x" * 201):
        assert michael.patch(url, json={"name": bad}).status_code == 422

    assert michael.delete(url).status_code == 204
    assert michael.get(url).status_code == 404
    assert michael.get("/api/playlists").json()["playlists"] == []
    # The songs stay in the Library.
    assert library(michael)["total"] == 1


def test_entries_of_another_playlist_are_refused(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    (walk,) = songs(michael, make_audio, "Walk of Life")
    one = create(michael, "One", [walk])
    two = create(michael, "Two", [walk])
    url = f"/api/playlists/{one['id']}"

    for path, body in (
        ("remove", {"entry_ids": entry_ids(two)}),
        ("move", {"entry_ids": entry_ids(two)}),
        ("move", {"entry_ids": entry_ids(one), "before": entry_ids(two)[0]}),
        ("add", {"track_ids": [walk], "before": entry_ids(two)[0]}),
    ):
        response = michael.post(f"{url}/{path}", json=body)
        assert response.status_code == 400, path
        assert response.json()["detail"] == "Not in this Playlist."


def test_removing_a_member_removes_their_playlists(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    (walk,) = songs(michael, make_audio, "Walk of Life")
    mette = other_device(michael, "mette")
    create(mette, "Hers", [walk])

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(delete(Member).where(Member.username == "mette"))
        db.commit()
        count = db.execute(
            text(
                "select (select count(*) from playlists),"
                " (select count(*) from playlist_entries)"
            )
        ).one()

    assert tuple(count) == (0, 0)
    assert library(michael)["total"] == 1


def test_moving_songs_above_an_entry_that_cannot_exist_is_refused(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    playlist = create(michael, "Mix", songs(michael, make_audio, "A", "B"))

    response = michael.post(
        f"/api/playlists/{playlist['id']}/move",
        json={"entry_ids": [playlist["entries"][0]["entry_id"]], "before": 0},
    )

    assert response.status_code == 400
