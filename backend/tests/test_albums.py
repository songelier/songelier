"""The HTTP API seam: browsing by Album and by artist."""

from datetime import timedelta
from pathlib import Path

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    embed_artwork,
    inbox,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from songelier.storage.models import Track, utcnow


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
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        miles,
        *brothers_in_arms(make_audio, "So Far Away"),
        *brothers_in_arms(
            make_audio,
            "Money for Nothing",
            album=" brothers in arms ",
            albumartist="DIRE STRAITS",
        ),
        *now_14(make_audio),
    )
    add_all(miles)

    page = get(miles, "/api/collection/albums")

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
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"))
    add_all(miles)
    maud = other_device(miles, "maud")
    first = library(miles)["tracks"][0]["id"]
    maud.post("/api/library/add", json={"track_ids": [first]})

    (hers,) = get(maud, "/api/library/albums")["albums"]
    (in_collection,) = get(maud, "/api/collection/albums")["albums"]

    assert (hers["songs"], hers["in_library"]) == (1, 1)
    assert (in_collection["songs"], in_collection["in_library"]) == (2, 1)
    assert get(maud, "/api/library", album=hers["key"])["total"] == 1
    assert get(maud, "/api/collection", album=hers["key"])["total"] == 2


def test_two_imports_of_an_album_are_one_album_with_every_copy_listed(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    songs = brothers_in_arms(make_audio, "So Far Away")
    upload(miles, *songs)
    add_all(miles)
    maud = other_device(miles, "maud")
    upload(maud, *songs)
    add_all(maud)

    (album,) = get(miles, "/api/collection/albums")["albums"]
    rows = get(miles, "/api/collection", album=album["key"])["tracks"]

    assert album["songs"] == 2
    assert [r["imported_by"] for r in rows] == ["miles", "maud"]


def test_an_album_lists_its_songs_in_track_order_and_gives_all_ids(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, *reversed(brothers_in_arms(make_audio, "One", "Two", "Three")))
    upload(miles, make_audio("mp3", title="Elsewhere", album="Other"))
    add_all(miles)
    (album,) = [
        a
        for a in get(miles, "/api/library/albums")["albums"]
        if a["title"] == "Brothers in Arms"
    ]

    titles = [
        t["title"] for t in get(miles, "/api/library", album=album["key"])["tracks"]
    ]
    ids = get(miles, "/api/library/ids", album=album["key"])["ids"]

    assert titles == ["One", "Two", "Three"]
    assert len(ids) == 3


def test_artists_list_album_artists_with_their_albums_and_songs(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        miles,
        *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"),
        *brothers_in_arms(make_audio, "Telegraph Road", album="Love over Gold"),
        *now_14(make_audio),
    )
    add_all(miles)

    artists = get(miles, "/api/library/artists")["artists"]
    dire_straits = artists[1]
    albums = get(miles, "/api/library/albums", artist=dire_straits["key"])["albums"]
    songs = get(miles, "/api/library", artist=dire_straits["key"])["tracks"]

    assert [(a["name"], a["albums"], a["songs"]) for a in artists] == [
        ("Compilations", 1, 2),
        ("Dire Straits", 2, 3),
    ]
    assert dire_straits["in_library"] == 3
    assert sorted(a["title"] for a in albums) == ["Brothers in Arms", "Love over Gold"]
    assert {a["artist_key"] for a in albums} == {dire_straits["key"]}
    assert len(songs) == 3


def test_adding_and_removing_a_whole_album(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"))
    upload(miles, *now_14(make_audio))
    add_all(miles)
    maud = other_device(miles, "maud")
    album = next(
        a
        for a in get(maud, "/api/collection/albums")["albums"]
        if a["title"] == "Brothers in Arms"
    )

    ids = get(maud, "/api/collection/ids", album=album["key"])["ids"]
    maud.post("/api/library/add", json={"track_ids": ids})
    assert get(maud, "/api/library")["total"] == 2

    mine = get(maud, "/api/library/ids", album=album["key"])["ids"]
    maud.post("/api/library/remove", json={"track_ids": mine})
    assert get(maud, "/api/library")["total"] == 0
    assert get(miles, "/api/library")["total"] == 4  # untouched


def test_an_album_names_a_song_with_artwork_for_its_cover(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    plain, covered = brothers_in_arms(make_audio, "So Far Away", "Walk of Life")
    upload(miles, plain, embed_artwork(covered))
    add_all(miles)

    (album,) = get(miles, "/api/library/albums")["albums"]
    response = miles.get(f"/api/tracks/{album['artwork_track_id']}/artwork")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_an_album_without_artwork_says_so(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, *brothers_in_arms(make_audio, "So Far Away"))
    add_all(miles)

    (album,) = get(miles, "/api/library/albums")["albums"]

    assert album["artwork_track_id"] is None


def test_songs_carry_their_album_and_come_album_by_album(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        miles,
        *brothers_in_arms(make_audio, "So Far Away"),
        *now_14(make_audio),
        # The same Album, typed differently: still listed with it.
        *brothers_in_arms(
            make_audio, "Walk of Life", album="brothers in arms ", tracknumber="3"
        ),
    )
    add_all(miles)

    page = get(miles, "/api/library")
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
    miles: TestClient, make_audio: AudioFactory
) -> None:
    """Many Albums have it on some songs only. The Inbox, the song lists and
    the file names must agree."""
    without = {k: v for k, v in WALK_OF_LIFE.items() if k != "discnumber"}
    upload(
        miles,
        make_audio("mp3", **{**without, "title": "Two", "tracknumber": "2"}),
        make_audio("mp3", **{**WALK_OF_LIFE, "title": "One", "tracknumber": "1"}),
        make_audio(
            "mp3",
            **{**WALK_OF_LIFE, "title": "Three", "tracknumber": "1", "discnumber": "2"},
        ),
    )
    in_order = ["One", "Two", "Three"]

    (waiting,) = inbox(miles)["albums"]
    assert [t["title"] for t in waiting["tracks"]] == in_order
    add_all(miles)
    assert [t["title"] for t in library(miles)["tracks"]] == in_order


def test_the_collection_can_show_only_what_isnt_in_my_library(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, *brothers_in_arms(make_audio, "So Far Away", "Walk of Life"))
    upload(miles, *now_14(make_audio))
    add_all(miles)
    maud = other_device(miles, "maud")
    songs = get(maud, "/api/collection", sort="title")["tracks"]
    walk_of_life = next(s["id"] for s in songs if s["title"] == "Walk of Life")
    maud.post("/api/library/add", json={"track_ids": [walk_of_life]})

    songs = get(maud, "/api/collection", not_in_library=True)
    albums = get(maud, "/api/collection/albums", not_in_library=True)
    artists = get(maud, "/api/collection/artists", not_in_library=True)

    assert songs["total"] == 3
    assert walk_of_life not in [s["id"] for s in songs["tracks"]]
    assert {(a["title"], a["songs"]) for a in albums["albums"]} == {
        ("Brothers in Arms", 1),
        ("Now 14", 2),
    }
    assert artists["total"] == 2
    # Miles brought all of it, so all of it is in Miles's Library.
    assert get(miles, "/api/collection", not_in_library=True)["total"] == 0


def test_the_collection_can_show_only_what_was_added_lately(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, *brothers_in_arms(make_audio, "So Far Away"))
    upload(miles, *now_14(make_audio))
    add_all(miles)
    with Session(miles.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(
            update(Track)
            .where(Track.album == "Now 14")
            .values(imported_at=utcnow() - timedelta(days=40))
        )
        db.commit()

    def titles(path: str, field: str, days: int) -> list[str]:
        rows = get(miles, path, added_days=days)[field]
        return sorted(row.get("title") or row["name"] for row in rows)

    assert titles("/api/collection", "tracks", 30) == ["So Far Away"]
    assert titles("/api/collection/albums", "albums", 30) == ["Brothers in Arms"]
    assert titles("/api/collection/artists", "artists", 30) == ["Dire Straits"]
    assert len(titles("/api/collection", "tracks", 90)) == 3
    assert miles.get("/api/collection", params={"added_days": 0}).status_code == 422
