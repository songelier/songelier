"""The HTTP API seam: browsing the Collection and curating my Library."""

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


def collection(client: TestClient, **params: object) -> dict:
    response = client.get("/api/collection", params=params)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return response.json()


def ids_by_title(client: TestClient) -> dict[str, int]:
    return {t["title"]: t["id"] for t in collection(client)["tracks"]}


def add(client: TestClient, ids: list[int]) -> dict:
    response = client.post("/api/library/add", json={"track_ids": ids})
    assert response.status_code == 200, response.text
    return response.json()


def remove(client: TestClient, ids: list[int]) -> dict:
    response = client.post("/api/library/remove", json={"track_ids": ids})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_collection_shows_everyones_music_with_my_library_flag(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    mette = other_device(michael, "mette")
    upload(mette, make_audio("flac", title="Rent", artist="Pet Shop Boys"))
    add_all(mette)
    upload(mette, make_audio("flac", title="Still in my Inbox"))

    rows = {t["title"]: t for t in collection(mette)["tracks"]}

    assert set(rows) == {"Walk of Life", "Rent"}
    assert rows["Walk of Life"]["imported_by"] == "michael"
    assert rows["Walk of Life"]["in_library"] is False
    assert rows["Rent"]["imported_by"] == "mette"
    assert rows["Rent"]["in_library"] is True
    assert collection(mette)["total"] == 2


def test_duplicates_are_separate_rows(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    song = make_audio("mp3", **WALK_OF_LIFE)
    upload(michael, song)
    add_all(michael)
    mette = other_device(michael, "mette")
    upload(mette, song)
    add_all(mette)

    rows = collection(michael)["tracks"]

    assert [(t["title"], t["imported_by"]) for t in rows] == [
        ("Walk of Life", "michael"),
        ("Walk of Life", "mette"),
    ]


def test_the_collection_sorts_by_who_imported_and_when(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", title="First"))
    add_all(michael)
    mette = other_device(michael, "mette")
    upload(mette, make_audio("mp3", title="Second"))
    add_all(mette)

    def titles(**params: object) -> list[str]:
        return [t["title"] for t in collection(michael, **params)["tracks"]]

    assert titles(sort="imported_at", descending=True) == ["Second", "First"]
    assert titles(sort="imported_by") == ["Second", "First"]  # mette, michael


def test_adding_tracks_from_the_collection_in_bulk(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("mp3", **{**WALK_OF_LIFE, "title": "So Far Away"}),
    )
    add_all(michael)
    mette = other_device(michael, "mette")
    ids = list(ids_by_title(mette).values())

    assert add(mette, ids) == {"added": 2}
    assert add(mette, ids) == {"added": 0}  # already there

    assert library(mette)["total"] == 2
    assert all(t["in_library"] for t in collection(mette)["tracks"])


def test_only_collection_tracks_can_be_added(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    inbox_track = michael.get("/api/inbox").json()["albums"][0]["tracks"][0]["id"]

    for ids in ([inbox_track], [9999]):
        response = michael.post("/api/library/add", json={"track_ids": ids})
        assert response.status_code == 404


def test_removing_from_a_library_never_touches_the_collection_or_others(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        michael,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("mp3", **{**WALK_OF_LIFE, "title": "So Far Away"}),
    )
    add_all(michael)
    mette = other_device(michael, "mette")
    ids = ids_by_title(michael)
    add(mette, [ids["Walk of Life"]])

    assert remove(michael, list(ids.values())) == {"removed": 2}

    assert library(michael)["total"] == 0
    assert [t["title"] for t in library(mette)["tracks"]] == ["Walk of Life"]
    # So Far Away is now in nobody's Library, but still in the Collection.
    assert {t["title"] for t in collection(michael)["tracks"]} == {
        "Walk of Life",
        "So Far Away",
    }
    assert len(files_under(settings.music_root)) == 2
    assert remove(michael, list(ids.values())) == {"removed": 0}


def now_14(client: TestClient, make_audio: AudioFactory) -> None:
    """A compilation: every song by another artist, added to the Collection."""
    songs = [
        ("1", "Wouldn't Change a Thing", "Kylie Minogue"),
        ("2", "Doctorin' the Tardis", "The KLF"),
        ("3", "A Groovy Kind of Love", "Phil Collins"),
    ]
    upload(
        client,
        *(
            make_audio(
                "mp3",
                title=title,
                artist=artist,
                album="Now That's What I Call Music 14",
                tracknumber=number,
                compilation="1",
            )
            for number, title, artist in songs
        ),
    )
    add_all(client)


def test_sorting_by_album_keeps_each_album_in_track_order(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    now_14(michael, make_audio)
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)

    titles = [t["title"] for t in collection(michael, sort="album")["tracks"]]
    reversed_titles = [
        t["title"] for t in collection(michael, sort="album", descending=True)["tracks"]
    ]

    assert titles == [
        "Walk of Life",  # Brothers in Arms
        "Wouldn't Change a Thing",
        "Doctorin' the Tardis",
        "A Groovy Kind of Love",
    ]
    # The albums swap, but each album still plays from its first track.
    assert reversed_titles == titles[1:] + titles[:1]


def test_the_default_order_keeps_compilations_together(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    now_14(michael, make_audio)
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)

    titles = [t["title"] for t in library(michael)["tracks"]]

    # By album artist: "Compilations" before "Dire Straits".
    assert titles == [
        "Wouldn't Change a Thing",
        "Doctorin' the Tardis",
        "A Groovy Kind of Love",
        "Walk of Life",
    ]


def test_the_collection_sorts_by_track_and_disc_number(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    now_14(michael, make_audio)
    upload(
        michael,
        make_audio("mp3", **{**WALK_OF_LIFE, "tracknumber": "9", "discnumber": "2"}),
    )
    add_all(michael)

    by_track = [t["title"] for t in collection(michael, sort="track_number")["tracks"]]
    by_disc = collection(michael, sort="disc_number", descending=True)["tracks"]

    assert by_track == [
        "Wouldn't Change a Thing",
        "Doctorin' the Tardis",
        "A Groovy Kind of Love",
        "Walk of Life",
    ]
    assert by_disc[0]["title"] == "Walk of Life"
