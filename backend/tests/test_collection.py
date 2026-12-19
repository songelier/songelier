"""The HTTP API seam: browsing the Collection and curating my Library."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    collection,
    files_under,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient

from songelier.settings import Settings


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
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)
    maud = other_device(miles, "maud")
    upload(maud, make_audio("flac", title="Rent", artist="Pet Shop Boys"))
    add_all(maud)
    upload(maud, make_audio("flac", title="Still in my Inbox"))

    rows = {t["title"]: t for t in collection(maud)["tracks"]}

    assert set(rows) == {"Walk of Life", "Rent"}
    assert rows["Walk of Life"]["imported_by"] == "miles"
    assert rows["Walk of Life"]["in_library"] is False
    assert rows["Rent"]["imported_by"] == "maud"
    assert rows["Rent"]["in_library"] is True
    assert collection(maud)["total"] == 2


def test_duplicates_are_separate_rows(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    song = make_audio("mp3", **WALK_OF_LIFE)
    upload(miles, song)
    add_all(miles)
    maud = other_device(miles, "maud")
    upload(maud, song)
    add_all(maud)

    rows = collection(miles)["tracks"]

    assert [(t["title"], t["imported_by"]) for t in rows] == [
        ("Walk of Life", "miles"),
        ("Walk of Life", "maud"),
    ]


def test_the_collection_sorts_by_who_imported_and_when(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", title="First"))
    add_all(miles)
    maud = other_device(miles, "maud")
    upload(maud, make_audio("mp3", title="Second"))
    add_all(maud)

    def titles(**params: object) -> list[str]:
        return [t["title"] for t in collection(miles, **params)["tracks"]]

    assert titles(sort="imported_at", descending=True) == ["Second", "First"]
    assert titles(sort="imported_by") == ["Second", "First"]  # maud, miles


def test_adding_tracks_from_the_collection_in_bulk(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        miles,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("mp3", **{**WALK_OF_LIFE, "title": "So Far Away"}),
    )
    add_all(miles)
    maud = other_device(miles, "maud")
    ids = list(ids_by_title(maud).values())

    assert add(maud, ids) == {"added": 2}
    assert add(maud, ids) == {"added": 0}  # already there

    assert library(maud)["total"] == 2
    assert all(t["in_library"] for t in collection(maud)["tracks"])


def test_only_collection_tracks_can_be_added(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    inbox_track = miles.get("/api/inbox").json()["albums"][0]["tracks"][0]["id"]

    for ids in ([inbox_track], [9999]):
        response = miles.post("/api/library/add", json={"track_ids": ids})
        assert response.status_code == 404


def test_removing_from_a_library_never_touches_the_collection_or_others(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        miles,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio("mp3", **{**WALK_OF_LIFE, "title": "So Far Away"}),
    )
    add_all(miles)
    maud = other_device(miles, "maud")
    ids = ids_by_title(miles)
    add(maud, [ids["Walk of Life"]])

    assert remove(miles, list(ids.values())) == {"removed": 2}

    assert library(miles)["total"] == 0
    assert [t["title"] for t in library(maud)["tracks"]] == ["Walk of Life"]
    # So Far Away is now in nobody's Library, but still in the Collection.
    assert {t["title"] for t in collection(miles)["tracks"]} == {
        "Walk of Life",
        "So Far Away",
    }
    assert len(files_under(settings.music_root)) == 2
    assert remove(miles, list(ids.values())) == {"removed": 0}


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
    miles: TestClient, make_audio: AudioFactory
) -> None:
    now_14(miles, make_audio)
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)

    titles = [t["title"] for t in collection(miles, sort="album")["tracks"]]
    reversed_titles = [
        t["title"] for t in collection(miles, sort="album", descending=True)["tracks"]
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
    miles: TestClient, make_audio: AudioFactory
) -> None:
    now_14(miles, make_audio)
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)

    titles = [t["title"] for t in library(miles)["tracks"]]

    # By album artist: "Compilations" before "Dire Straits".
    assert titles == [
        "Wouldn't Change a Thing",
        "Doctorin' the Tardis",
        "A Groovy Kind of Love",
        "Walk of Life",
    ]


def test_the_collection_sorts_by_track_and_disc_number(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    now_14(miles, make_audio)
    upload(
        miles,
        make_audio("mp3", **{**WALK_OF_LIFE, "tracknumber": "9", "discnumber": "2"}),
    )
    add_all(miles)

    by_track = [t["title"] for t in collection(miles, sort="track_number")["tracks"]]
    by_disc = collection(miles, sort="disc_number", descending=True)["tracks"]

    assert by_track == [
        "Wouldn't Change a Thing",
        "Doctorin' the Tardis",
        "A Groovy Kind of Love",
        "Walk of Life",
    ]
    assert by_disc[0]["title"] == "Walk of Life"
