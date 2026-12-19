"""The HTTP API seam: a Member's saved preferences, such as the
columns of their song lists, the sort order and the view last chosen."""

from conftest import other_device
from fastapi.testclient import TestClient


def preferences(client: TestClient) -> dict:
    return client.get("/api/me").json()["preferences"]


def test_a_new_member_has_no_preferences(miles: TestClient) -> None:
    assert preferences(miles) == {}


def test_preferences_are_saved_by_their_top_level_keys(miles: TestClient) -> None:
    columns = {"library.wide": ["title", "seconds", "track_number"]}
    miles.patch("/api/me/preferences", json={"view": "albums", "columns": columns})

    response = miles.patch(
        "/api/me/preferences",
        json={"sort": {"library": {"key": "plays", "descending": True}}, "view": None},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "columns": columns,
        "sort": {"library": {"key": "plays", "descending": True}},
    }
    assert preferences(miles) == response.json()


def test_each_member_has_their_own(miles: TestClient) -> None:
    miles.patch("/api/me/preferences", json={"view": "artists"})
    maud = other_device(miles, "maud")

    assert preferences(maud) == {}
    assert preferences(miles) == {"view": "artists"}


def test_preferences_are_kept_small(miles: TestClient) -> None:
    response = miles.patch("/api/me/preferences", json={"notes": "x" * 20_000})

    assert response.status_code == 400
    assert response.json()["detail"] == "Preferences are too big."
    assert preferences(miles) == {}


VIEWS = {
    "columns": {"library.wide": ["title", "artist"]},
    "sort": {"playlists": {"key": "title", "descending": False}},
    "view": "albums",
    "inbox_view": "songs",
}


def test_resetting_views_forgets_columns_sorts_and_the_view(
    miles: TestClient,
) -> None:
    miles.patch("/api/me/preferences", json={**VIEWS, "other": 1})

    response = miles.post("/api/me/preferences/reset-views")

    assert response.status_code == 200, response.text
    # Only the view preferences: anything else saved stays.
    assert response.json() == {"other": 1}
    assert preferences(miles) == {"other": 1}


def test_an_admin_resets_another_members_views(miles: TestClient) -> None:
    maud = other_device(miles, "maud")
    maud.patch("/api/me/preferences", json=VIEWS)
    miles.patch("/api/me/preferences", json=VIEWS)
    maud_id = next(
        m["id"]
        for m in miles.get("/api/members").json()["members"]
        if m["username"] == "maud"
    )

    response = miles.post(f"/api/members/{maud_id}/reset-views")

    assert response.status_code == 204, response.text
    assert preferences(maud) == {}
    assert preferences(miles) == VIEWS
    assert miles.post("/api/members/999/reset-views").status_code == 404
    refused = maud.post(f"/api/members/{maud_id}/reset-views")
    assert refused.status_code == 403
