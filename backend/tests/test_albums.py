"""The HTTP API seam: browsing by Album and by artist."""

from pathlib import Path

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    inbox,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from test_artwork import embed_artwork


def get(client: TestClient, path: str, **params: object) -> dict:
    response = client.get(path, params=params)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return response.json()


def brothers_in_arms(make_audio: AudioFactory, *titles: str, **tags: str) -> list[Path]:
    return [
        make_audio("mp3", **{**WALK_OF_LIFE, "title": t, "tracknumber": str(n), **tags})
        for n, t in enumerate(titles, start=1)
    ]


def now_14(make_audio: AudioFactory) -> list[Path]:
    return [
        make_audio("mp3", title=t, artist=a, album="Now 14", compilation="1")
        for t, a in (("Doctorin' the Tardis", "The KLF"), ("Heart", "Pet Shop Boys"))
    ]


def test_albums_group_tracks_ignoring_case_and_spaces(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        *brothers_in_arms(make_audio, "So Far Away"),
        *brothers_in_arms(
            make_audio,
            "Money for Nothing",
            album=" brothers in arms ",
            albumartist="DIRE STRAITS",
        ),
        *now_14(make_audio),
    )
    add_all(michael)

    page = get(michael, "/api/collection/albums")

    assert page["total"] == 2
    albums = {a["title"].strip().lower(): a for a in page["albums"]}
    assert albums["brothers in arms"]["songs"] == 2
    assert albums["now 14"]["artist"] == "Compilations"
    assert albums["now 14"]["compilation"] is True
    # Ordered by album artist: Compilations before Dire Straits.
    assert [a["title"].strip().lower() for a in page["albums"]] == [
        "now 14",
        "brothers in arms",
    ]


def test_an_album_in_my_library_shows_only_my_songs_of_it(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"))
    add_all(michael)
    mette = other_device(michael, "mette")
    first = library(michael)["tracks"][0]["id"]
    mette.post("/api/library/add", json={"track_ids": [first]})

    (hers,) = get(mette, "/api/library/albums")["albums"]
    (in_collection,) = get(mette, "/api/collection/albums")["albums"]

    assert (hers["songs"], hers["in_library"]) == (1, 1)
    assert (in_collection["songs"], in_collection["in_library"]) == (2, 1)
    assert get(mette, "/api/library", album=hers["key"])["total"] == 1
    assert get(mette, "/api/collection", album=hers["key"])["total"] == 2


def test_two_imports_of_an_album_are_one_album_with_every_copy_listed(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(make_audio, "So Far Away")
    upload(michael, *songs)
    add_all(michael)
    mette = other_device(michael, "mette")
    upload(mette, *songs)
    add_all(mette)

    (album,) = get(michael, "/api/collection/albums")["albums"]
    rows = get(michael, "/api/collection", album=album["key"])["tracks"]

    assert album["songs"] == 2
    assert [r["imported_by"] for r in rows] == ["michael", "mette"]


def test_an_album_lists_its_songs_in_track_order_and_gives_all_ids(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, *reversed(brothers_in_arms(make_audio, "One", "Two", "Three")))
    upload(michael, make_audio("mp3", title="Elsewhere", album="Other"))
    add_all(michael)
    (album,) = [
        a
        for a in get(michael, "/api/library/albums")["albums"]
        if a["title"] == "Brothers in Arms"
    ]

    titles = [
        t["title"] for t in get(michael, "/api/library", album=album["key"])["tracks"]
    ]
    ids = get(michael, "/api/library/ids", album=album["key"])["ids"]

    assert titles == ["One", "Two", "Three"]
    assert len(ids) == 3


def test_artists_list_album_artists_with_their_albums_and_songs(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"),
        *brothers_in_arms(make_audio, "Telegraph Road", album="Love over Gold"),
        *now_14(make_audio),
    )
    add_all(michael)

    artists = get(michael, "/api/library/artists")["artists"]
    dire_straits = artists[1]
    albums = get(michael, "/api/library/albums", artist=dire_straits["key"])["albums"]
    songs = get(michael, "/api/library", artist=dire_straits["key"])["tracks"]

    assert [(a["name"], a["albums"], a["songs"]) for a in artists] == [
        ("Compilations", 1, 2),
        ("Dire Straits", 2, 3),
    ]
    assert dire_straits["in_library"] == 3
    assert sorted(a["title"] for a in albums) == ["Brothers in Arms", "Love over Gold"]
    assert {a["artist_key"] for a in albums} == {dire_straits["key"]}
    assert len(songs) == 3


def test_adding_and_removing_a_whole_album(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"))
    upload(michael, *now_14(make_audio))
    add_all(michael)
    mette = other_device(michael, "mette")
    album = next(
        a
        for a in get(mette, "/api/collection/albums")["albums"]
        if a["title"] == "Brothers in Arms"
    )

    ids = get(mette, "/api/collection/ids", album=album["key"])["ids"]
    mette.post("/api/library/add", json={"track_ids": ids})
    assert get(mette, "/api/library")["total"] == 2

    mine = get(mette, "/api/library/ids", album=album["key"])["ids"]
    mette.post("/api/library/remove", json={"track_ids": mine})
    assert get(mette, "/api/library")["total"] == 0
    assert get(michael, "/api/library")["total"] == 4  # untouched


def test_an_album_names_a_song_with_artwork_for_its_cover(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    plain, covered = brothers_in_arms(make_audio, "So Far Away", "Walk of Life")
    upload(michael, plain, embed_artwork(covered))
    add_all(michael)

    (album,) = get(michael, "/api/library/albums")["albums"]
    response = michael.get(f"/api/tracks/{album['artwork_track_id']}/artwork")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_an_album_without_artwork_says_so(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, *brothers_in_arms(make_audio, "So Far Away"))
    add_all(michael)

    (album,) = get(michael, "/api/library/albums")["albums"]

    assert album["artwork_track_id"] is None


def test_songs_carry_their_album_and_come_album_by_album(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        *brothers_in_arms(make_audio, "So Far Away"),
        *now_14(make_audio),
        # The same Album, typed differently: still listed with it.
        *brothers_in_arms(
            make_audio, "Walk of Life", album="brothers in arms ", tracknumber="3"
        ),
    )
    add_all(michael)

    page = get(michael, "/api/library")
    rows = page["tracks"]

    assert [(r["title"], r["album_artist"], r["track_number"]) for r in rows] == [
        ("Doctorin' the Tardis", "Compilations", None),
        ("Heart", "Compilations", None),
        ("So Far Away", "Dire Straits", 1),
        ("Walk of Life", "Dire Straits", 3),
    ]
    assert rows[2]["album_key"] == rows[3]["album_key"]
    assert rows[2]["year"] == 1985
    assert page["total_albums"] == 2


def test_songs_without_a_disc_number_are_on_the_first_disc(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    """Many Albums have it on some songs only. The Inbox, the song lists and
    the file names must agree."""
    without = {k: v for k, v in WALK_OF_LIFE.items() if k != "discnumber"}
    upload(
        michael,
        make_audio("mp3", **{**without, "title": "Two", "tracknumber": "2"}),
        make_audio("mp3", **{**WALK_OF_LIFE, "title": "One", "tracknumber": "1"}),
        make_audio(
            "mp3",
            **{**WALK_OF_LIFE, "title": "Three", "tracknumber": "1", "discnumber": "2"},
        ),
    )
    in_order = ["One", "Two", "Three"]

    (waiting,) = inbox(michael)["albums"]
    assert [t["title"] for t in waiting["tracks"]] == in_order
    add_all(michael)
    assert [t["title"] for t in library(michael)["tracks"]] == in_order
