"""The HTTP API seam: searching My Library and the Collection."""

from conftest import AudioFactory, add_all, inbox_ids, other_device, upload
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from songelier.storage.models import Track


def titles(client: TestClient, path: str, q: str, **params: object) -> list[str]:
    response = client.get(path, params={"q": q, **params})  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return [t["title"] for t in response.json()["tracks"]]


def song(make_audio: AudioFactory, title: str, artist: str, album: str = "Rumours"):
    return make_audio("mp3", title=title, artist=artist, album=album)


def test_finds_songs_by_the_start_of_words_in_any_field(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        song(make_audio, "Dreams", "Fleetwood Mac"),
        song(make_audio, "Go Your Own Way", "Fleetwood Mac"),
        song(make_audio, "Enjoy the Silence", "Depeche Mode", album="Violator"),
        song(make_audio, "Himlen Rund Hörnet", "Lisa Nilsson", album="Himlabrand"),
    )
    add_all(michael)

    assert titles(michael, "/api/library", "fleet mac", sort="title") == [
        "Dreams",
        "Go Your Own Way",
    ]
    assert titles(michael, "/api/library", "silen") == ["Enjoy the Silence"]
    assert titles(michael, "/api/library", "violator") == ["Enjoy the Silence"]
    assert titles(michael, "/api/library", "DREAMS fleet") == ["Dreams"]
    assert titles(michael, "/api/library", "hornet") == ["Himlen Rund Hörnet"]
    assert titles(michael, "/api/library", "fleet silence") == []


def test_odd_input_is_searched_as_plain_words(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, song(make_audio, "Don't Stop", "Fleetwood Mac"))
    add_all(michael)

    assert titles(michael, "/api/library", "don't") == ["Don't Stop"]
    assert titles(michael, "/api/library", '"stop* (') == ["Don't Stop"]
    assert titles(michael, "/api/library", "stop OR love") == []  # plain words
    assert titles(michael, "/api/library", "  ") == ["Don't Stop"]  # no filter


def test_my_library_finds_only_my_songs_and_the_collection_finds_all(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, song(make_audio, "Dreams", "Fleetwood Mac"))
    add_all(michael)
    mette = other_device(michael, "mette")

    assert titles(mette, "/api/library", "dreams") == []
    assert titles(mette, "/api/collection", "dreams") == ["Dreams"]


def test_search_narrows_ids_albums_and_artists_and_pages(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        *[song(make_audio, f"Dream {n}", "Fleetwood Mac") for n in range(3)],
        song(make_audio, "Enjoy the Silence", "Depeche Mode", album="Violator"),
    )
    add_all(michael)

    page = michael.get("/api/library", params={"q": "dream", "limit": 2}).json()
    ids = michael.get("/api/library/ids", params={"q": "dream"}).json()["ids"]
    albums = michael.get("/api/library/albums", params={"q": "dream"}).json()
    artists = michael.get("/api/library/artists", params={"q": "dream"}).json()

    assert (page["total"], len(page["tracks"]), page["total_albums"]) == (3, 2, 1)
    assert len(ids) == 3
    assert [a["title"] for a in albums["albums"]] == ["Rumours"]
    assert [(a["name"], a["songs"]) for a in artists["artists"]] == [
        ("Fleetwood Mac", 3)
    ]


def test_the_index_follows_new_edited_and_deleted_tracks(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, song(make_audio, "Dreams", "Fleetwood Mac"))
    add_all(michael)
    assert titles(michael, "/api/collection", "dreams") == ["Dreams"]

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(Track).values(title="Landslide"))
        db.commit()
    assert titles(michael, "/api/collection", "dreams") == []
    assert titles(michael, "/api/collection", "landslide") == ["Landslide"]

    # Discarding from the Inbox deletes the Track; a new one is found alone.
    upload(michael, song(make_audio, "Seven Wonders", "Fleetwood Mac"))
    michael.post("/api/inbox/discard", json={"track_ids": inbox_ids(michael)})
    upload(michael, song(make_audio, "Seven Wonders", "Fleetwood Mac"))
    add_all(michael)
    assert titles(michael, "/api/collection", "seven") == ["Seven Wonders"]
