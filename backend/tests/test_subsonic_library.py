"""The OpenSubsonic seam: ratings, loved songs and plays from a phone app,
checked through the web API, where the Member sees them.

Every JSON answer is checked against the pinned OpenSubsonic schema.
"""

from datetime import datetime

import pytest
from conftest import WALK_OF_LIFE, AudioFactory, add_all, library, other_device, upload
from fastapi.testclient import TestClient
from subsonic_schema import assert_conforms, call, failure, make_key

SO_FAR_AWAY = {**WALK_OF_LIFE, "title": "So Far Away", "tracknumber": "1/9"}


@pytest.fixture
def songs(michael: TestClient, make_audio: AudioFactory) -> dict[str, str]:
    """Two songs in the Collection and Michael's Library, by title."""
    upload(michael, make_audio("mp3", **WALK_OF_LIFE), make_audio("mp3", **SO_FAR_AWAY))
    add_all(michael)
    return {t["title"]: f"tr-{t['id']}" for t in library(michael)["tracks"]}


def as_seen(client: TestClient, title: str) -> dict:
    """A song as the web app shows it in the Member's Library."""
    (track,) = [t for t in library(client)["tracks"] if t["title"] == title]
    return track


def ok(client: TestClient, method: str, **params: str | list[str]) -> None:
    """Call a method that answers with nothing but "ok"; `id` may be a list."""
    response = client.get(f"/rest/{method}", params={"f": "json", **params})
    assert assert_conforms(method, response)["status"] == "ok", response.text


def test_a_rating_from_the_phone_shows_in_the_web_app(
    michael: TestClient, songs: dict[str, str]
) -> None:
    key = make_key(michael)

    ok(michael, "setRating", apiKey=key, id=songs["Walk of Life"], rating="4")
    assert as_seen(michael, "Walk of Life")["rating"] == 4

    ok(michael, "setRating", apiKey=key, id=songs["Walk of Life"], rating="0")
    assert as_seen(michael, "Walk of Life")["rating"] == 0


def test_loving_songs_from_the_phone(
    michael: TestClient, songs: dict[str, str]
) -> None:
    key = make_key(michael)
    both = [songs["Walk of Life"], songs["So Far Away"]]

    ok(michael, "star", apiKey=key, id=both)
    loved = call(michael, "getStarred2", apiKey=key)["starred2"]
    older = call(michael, "getStarred", apiKey=key)["starred"]

    assert as_seen(michael, "Walk of Life")["mark"] == "loved"
    assert as_seen(michael, "So Far Away")["mark"] == "loved"
    assert [s["title"] for s in loved["song"]] == ["So Far Away", "Walk of Life"]
    assert all("starred" in s for s in loved["song"])
    assert len(older["song"]) == 2

    ok(michael, "unstar", apiKey=key, id=songs["So Far Away"])

    assert as_seen(michael, "So Far Away")["mark"] is None
    assert as_seen(michael, "Walk of Life")["mark"] == "loved"


def test_unstar_leaves_a_disliked_song_disliked(
    michael: TestClient, songs: dict[str, str]
) -> None:
    number = songs["So Far Away"].removeprefix("tr-")
    michael.patch(f"/api/library/{number}", json={"mark": "disliked"})

    ok(michael, "unstar", apiKey=make_key(michael), id=songs["So Far Away"])

    assert as_seen(michael, "So Far Away")["mark"] == "disliked"


def test_rating_or_loving_a_collection_song_adds_it_to_my_library(
    michael: TestClient, songs: dict[str, str]
) -> None:
    mette = other_device(michael, "mette")
    key = make_key(mette, "Mette's iPad")

    ok(mette, "setRating", apiKey=key, id=songs["Walk of Life"], rating="5")
    ok(mette, "star", apiKey=key, id=songs["So Far Away"])
    ok(mette, "setRating", apiKey=key, id=songs["So Far Away"], rating="0")

    assert as_seen(mette, "Walk of Life")["rating"] == 5
    assert as_seen(mette, "So Far Away")["mark"] == "loved"
    # Michael's own data is untouched.
    assert as_seen(michael, "Walk of Life")["rating"] == 0
    assert as_seen(michael, "So Far Away")["mark"] is None


def test_clearing_a_rating_doesnt_add_a_song(
    michael: TestClient, songs: dict[str, str]
) -> None:
    mette = other_device(michael, "mette")

    ok(
        mette,
        "setRating",
        apiKey=make_key(mette, "Mette's iPad"),
        id=songs["Walk of Life"],
        rating="0",
    )

    assert library(mette)["tracks"] == []


def test_a_play_from_the_phone_counts_at_the_time_it_was_made(
    michael: TestClient, songs: dict[str, str]
) -> None:
    key = make_key(michael)
    played = datetime(2026, 12, 1, 18, 30)
    earlier = datetime(2026, 11, 1, 8, 0)
    ms = {
        when: str(int((when - datetime(1970, 1, 1)).total_seconds() * 1000))
        for when in (played, earlier)
    }

    ok(michael, "scrobble", apiKey=key, id=songs["Walk of Life"], time=ms[played])
    # A play made offline even earlier, sent later: counted, but it isn't the last.
    ok(michael, "scrobble", apiKey=key, id=songs["Walk of Life"], time=ms[earlier])

    walk = as_seen(michael, "Walk of Life")
    assert walk["plays"] == 2
    assert walk["last_played"] == played.isoformat()


def test_now_playing_and_songs_outside_my_library_count_nothing(
    michael: TestClient, songs: dict[str, str]
) -> None:
    mette = other_device(michael, "mette")
    hers = make_key(mette, "Mette's iPad")

    ok(
        michael,
        "scrobble",
        apiKey=make_key(michael),
        id=songs["Walk of Life"],
        submission="false",
    )
    ok(mette, "scrobble", apiKey=hers, id=songs["Walk of Life"])

    assert as_seen(michael, "Walk of Life")["plays"] == 0
    assert library(mette)["tracks"] == []


def test_albums_and_artists_cant_be_loved_or_rated(
    michael: TestClient, songs: dict[str, str]
) -> None:
    key = make_key(michael)
    album = call(michael, "getSong", apiKey=key, id=songs["Walk of Life"])["song"][
        "albumId"
    ]

    for method, params in [
        ("star", {"albumId": album}),
        ("star", {"id": album}),
        ("unstar", {"artistId": "ar-1-YQ"}),
        ("setRating", {"id": album, "rating": "3"}),
        ("setRating", {"id": songs["Walk of Life"], "rating": "6"}),
    ]:
        error = failure(michael, method, apiKey=key, **params)
        assert error["code"] == 0, (method, params)
    assert "albums" in failure(michael, "star", apiKey=key, albumId=album)["message"]
    assert failure(michael, "star", apiKey=key, id="tr-999")["code"] == 70
    assert failure(michael, "star", apiKey=key)["code"] == 10


@pytest.mark.parametrize("time", ["1765500000000000000", "9" * 40, "²"])
def test_a_play_at_an_impossible_time_counts_as_now(
    michael: TestClient, songs: dict[str, str], time: str
) -> None:
    """Some apps send nanoseconds."""
    key = make_key(michael)

    ok(michael, "scrobble", apiKey=key, id=songs["Walk of Life"], time=time)

    assert as_seen(michael, "Walk of Life")["plays"] == 1


@pytest.mark.parametrize("number", ["²", "9" * 20, "9" * 5000])
def test_odd_numbers_are_answered_politely(michael: TestClient, number: str) -> None:
    key = make_key(michael)

    assert failure(michael, "getSong", apiKey=key, id=f"tr-{number}")["code"] == 70
    assert failure(michael, "getPlaylist", apiKey=key, id=f"pl-{number}")["code"] == 70
    for method, parameter in (
        ("getRandomSongs", {"size": number}),
        ("search3", {"query": "", "songOffset": number}),
    ):
        response = michael.get(
            f"/rest/{method}", params={"f": "json", "apiKey": key, **parameter}
        )
        assert_conforms(method, response)
