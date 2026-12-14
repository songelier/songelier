"""The HTTP API seam: a Member's saved preferences, such as the
columns of their song lists, the sort order and the view last chosen."""

from conftest import other_device
from fastapi.testclient import TestClient


def preferences(client: TestClient) -> dict:
    return client.get("/api/me").json()["preferences"]


def test_a_new_member_has_no_preferences(michael: TestClient) -> None:
    assert preferences(michael) == {}


def test_preferences_are_saved_by_their_top_level_keys(michael: TestClient) -> None:
    columns = {"library.wide": ["title", "seconds", "track_number"]}
    michael.patch("/api/me/preferences", json={"view": "albums", "columns": columns})

    response = michael.patch(
        "/api/me/preferences",
        json={"sort": {"library": {"key": "plays", "descending": True}}, "view": None},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "columns": columns,
        "sort": {"library": {"key": "plays", "descending": True}},
    }
    assert preferences(michael) == response.json()


def test_each_member_has_their_own(michael: TestClient) -> None:
    michael.patch("/api/me/preferences", json={"view": "artists"})
    mette = other_device(michael, "mette")

    assert preferences(mette) == {}
    assert preferences(michael) == {"view": "artists"}


def test_preferences_are_kept_small(michael: TestClient) -> None:
    response = michael.patch("/api/me/preferences", json={"notes": "x" * 20_000})

    assert response.status_code == 400
    assert response.json()["detail"] == "Preferences are too big."
    assert preferences(michael) == {}


VIEWS = {
    "columns": {"library.wide": ["title", "artist"]},
    "sort": {"playlists": {"key": "title", "descending": False}},
    "view": "albums",
    "inbox_view": "songs",
}


def test_resetting_views_forgets_columns_sorts_and_the_view(
    michael: TestClient,
) -> None:
    michael.patch("/api/me/preferences", json={**VIEWS, "other": 1})

    response = michael.post("/api/me/preferences/reset-views")

    assert response.status_code == 200, response.text
    # Only the view preferences: anything else saved stays.
    assert response.json() == {"other": 1}
    assert preferences(michael) == {"other": 1}


def test_an_admin_resets_another_members_views(michael: TestClient) -> None:
    mette = other_device(michael, "mette")
    mette.patch("/api/me/preferences", json=VIEWS)
    michael.patch("/api/me/preferences", json=VIEWS)
    mette_id = next(
        m["id"]
        for m in michael.get("/api/members").json()["members"]
        if m["username"] == "mette"
    )

    response = michael.post(f"/api/members/{mette_id}/reset-views")

    assert response.status_code == 204, response.text
    assert preferences(mette) == {}
    assert preferences(michael) == VIEWS
    assert michael.post("/api/members/999/reset-views").status_code == 404
    refused = mette.post(f"/api/members/{mette_id}/reset-views")
    assert refused.status_code == 403
