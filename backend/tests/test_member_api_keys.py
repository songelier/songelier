"""The HTTP API seam: Admins and Members' API keys, for a lost phone. Whether a
key still works is checked the way a phone app finds out: by logging in."""

from conftest import PASSWORD, log_in, make_link, other_device, use_link
from fastapi.testclient import TestClient
from subsonic_schema import call, make_key


def members(client: TestClient) -> dict[str, dict]:
    response = client.get("/api/members")
    assert response.status_code == 200, response.text
    return {m["username"]: m for m in response.json()["members"]}


def works(client: TestClient, key: str) -> bool:
    answer = call(client, "ping", apiKey=key)
    if answer["status"] == "failed":
        assert answer["error"]["code"] == 44, answer
    return answer["status"] == "ok"


def test_the_members_page_counts_api_keys(michael: TestClient) -> None:
    make_key(michael)
    mette = other_device(michael, "mette")
    make_key(mette, "Mette's iPhone")
    make_key(mette, "Mette's iPad")

    listed = members(michael)

    assert listed["michael"]["api_keys"] == 1
    assert listed["mette"]["api_keys"] == 2


def test_an_admin_revokes_all_of_a_members_keys(michael: TestClient) -> None:
    mine = make_key(michael)
    mette = other_device(michael, "mette")
    iphone, ipad = make_key(mette, "Mette's iPhone"), make_key(mette, "Mette's iPad")

    response = michael.post(
        f"/api/members/{members(michael)['mette']['id']}/revoke-api-keys"
    )

    assert response.status_code == 200
    assert response.json()["api_keys"] == 0
    assert not works(michael, iphone)
    assert not works(michael, ipad)
    assert works(michael, mine)
    # Mette is still logged in to the web app, and can make a new key.
    assert works(michael, make_key(mette, "Mette's new iPhone"))


def test_using_a_reset_link_revokes_the_keys_too(michael: TestClient) -> None:
    key = make_key(other_device(michael, "mette"), "Mette's iPhone")

    link = make_link(michael, "mette")
    assert works(michael, key)  # a link that isn't used changes nothing
    assert use_link(michael, link).status_code == 200

    log_in(michael, "michael")
    assert not works(michael, key)
    assert members(michael)["mette"]["api_keys"] == 0


def test_removing_a_member_removes_their_keys(michael: TestClient) -> None:
    key = make_key(other_device(michael, "mette"), "Mette's iPhone")

    response = michael.delete(f"/api/members/{members(michael)['mette']['id']}")

    assert response.status_code == 204
    assert not works(michael, key)


def test_changing_my_own_password_keeps_my_keys(michael: TestClient) -> None:
    mette = other_device(michael, "mette")
    key = make_key(mette, "Mette's iPhone")

    response = mette.put(
        "/api/me/password",
        json={"current_password": PASSWORD, "new_password": "a brand new password"},
    )

    assert response.status_code == 204
    assert works(michael, key)


def test_only_admins_see_and_revoke_other_members_keys(michael: TestClient) -> None:
    key = make_key(michael)
    michael_id = members(michael)["michael"]["id"]
    mette = other_device(michael, "mette")

    for response in (
        mette.get("/api/members"),
        mette.post(f"/api/members/{michael_id}/revoke-api-keys"),
    ):
        assert response.status_code == 403
        assert response.json()["detail"] == "Only Admins can manage Members."
    assert works(michael, key)
    assert michael.post("/api/members/999/revoke-api-keys").status_code == 404
