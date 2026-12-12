"""The HTTP API seam: rating, loving and disliking songs in my Library."""

import pytest
from conftest import WALK_OF_LIFE, AudioFactory, add_all, library, other_device, upload
from fastapi.testclient import TestClient


@pytest.fixture
def walk_of_life(michael: TestClient, make_audio: AudioFactory) -> int:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    return library(michael)["tracks"][0]["id"]


def rate(client: TestClient, track_id: int, **body: object) -> dict:
    response = client.patch(f"/api/library/{track_id}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_new_library_song_has_no_rating_or_mark(
    michael: TestClient, walk_of_life: int
) -> None:
    (track,) = library(michael)["tracks"]
    assert (track["rating"], track["mark"]) == (0, None)


def test_rating_and_marking_a_song_in_my_library(
    michael: TestClient, walk_of_life: int
) -> None:
    assert rate(michael, walk_of_life, rating=4) == {"rating": 4, "mark": None}
    assert rate(michael, walk_of_life, mark="loved") == {"rating": 4, "mark": "loved"}
    assert rate(michael, walk_of_life, mark="disliked")["mark"] == "disliked"

    (track,) = library(michael)["tracks"]
    assert (track["rating"], track["mark"]) == (4, "disliked")

    assert rate(michael, walk_of_life, rating=0, mark=None) == {
        "rating": 0,
        "mark": None,
    }


def test_ratings_and_marks_are_mine_alone(
    michael: TestClient, walk_of_life: int
) -> None:
    mette = other_device(michael, "mette")
    mette.post("/api/library/add", json={"track_ids": [walk_of_life]})

    rate(michael, walk_of_life, rating=5, mark="loved")
    rate(mette, walk_of_life, rating=2, mark="disliked")

    (mine,) = library(michael)["tracks"]
    (hers,) = library(mette)["tracks"]
    assert (mine["rating"], mine["mark"]) == (5, "loved")
    assert (hers["rating"], hers["mark"]) == (2, "disliked")
    (in_collection,) = michael.get("/api/collection").json()["tracks"]
    assert (in_collection["rating"], in_collection["mark"]) == (5, "loved")


def test_only_songs_in_my_library_can_be_rated(
    michael: TestClient, walk_of_life: int
) -> None:
    mette = other_device(michael, "mette")  # Walk of Life is not in her Library

    for track_id in (walk_of_life, 9999):
        response = mette.patch(f"/api/library/{track_id}", json={"rating": 3})
        assert response.status_code == 404
        assert response.json() == {"detail": "Not in your Library."}


@pytest.mark.parametrize("body", [{"rating": 6}, {"rating": -1}, {"mark": "meh"}])
def test_ratings_are_0_to_5_and_marks_loved_or_disliked(
    michael: TestClient, walk_of_life: int, body: dict
) -> None:
    response = michael.patch(f"/api/library/{walk_of_life}", json=body)
    assert response.status_code == 422


def test_my_library_sorts_by_rating(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        michael,
        *(make_audio("mp3", title=title) for title in ("Meh", "Great", "Fine")),
    )
    add_all(michael)
    ids = {t["title"]: t["id"] for t in library(michael)["tracks"]}
    rate(michael, ids["Great"], rating=5)
    rate(michael, ids["Fine"], rating=3)

    titles = [
        t["title"] for t in library(michael, sort="rating", descending=True)["tracks"]
    ]

    assert titles == ["Great", "Fine", "Meh"]
