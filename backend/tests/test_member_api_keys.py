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


def test_the_members_page_counts_api_keys(miles: TestClient) -> None:
    make_key(miles)
    maud = other_device(miles, "maud")
    make_key(maud, "Maud's iPhone")
    make_key(maud, "Maud's iPad")

    listed = members(miles)

    assert listed["miles"]["api_keys"] == 1
    assert listed["maud"]["api_keys"] == 2


def test_an_admin_revokes_all_of_a_members_keys(miles: TestClient) -> None:
    mine = make_key(miles)
    maud = other_device(miles, "maud")
    iphone, ipad = make_key(maud, "Maud's iPhone"), make_key(maud, "Maud's iPad")

    response = miles.post(
        f"/api/members/{members(miles)['maud']['id']}/revoke-api-keys"
    )

    assert response.status_code == 200
    assert response.json()["api_keys"] == 0
    assert not works(miles, iphone)
    assert not works(miles, ipad)
    assert works(miles, mine)
    # Maud is still logged in to the web app, and can make a new key.
    assert works(miles, make_key(maud, "Maud's new iPhone"))


def test_using_a_reset_link_revokes_the_keys_too(miles: TestClient) -> None:
    key = make_key(other_device(miles, "maud"), "Maud's iPhone")

    link = make_link(miles, "maud")
    assert works(miles, key)  # a link that isn't used changes nothing
    assert use_link(miles, link).status_code == 200

    log_in(miles, "miles")
    assert not works(miles, key)
    assert members(miles)["maud"]["api_keys"] == 0


def test_removing_a_member_removes_their_keys(miles: TestClient) -> None:
    key = make_key(other_device(miles, "maud"), "Maud's iPhone")

    response = miles.delete(f"/api/members/{members(miles)['maud']['id']}")

    assert response.status_code == 204
    assert not works(miles, key)


def test_changing_my_own_password_keeps_my_keys(miles: TestClient) -> None:
    maud = other_device(miles, "maud")
    key = make_key(maud, "Maud's iPhone")

    response = maud.put(
        "/api/me/password",
        json={"current_password": PASSWORD, "new_password": "a brand new password"},
    )

    assert response.status_code == 204
    assert works(miles, key)


def test_only_admins_see_and_revoke_other_members_keys(miles: TestClient) -> None:
    key = make_key(miles)
    miles_id = members(miles)["miles"]["id"]
    maud = other_device(miles, "maud")

    for response in (
        maud.get("/api/members"),
        maud.post(f"/api/members/{miles_id}/revoke-api-keys"),
    ):
        assert response.status_code == 403
        assert response.json()["detail"] == "Only Admins can manage Members."
    assert works(miles, key)
    assert miles.post("/api/members/999/revoke-api-keys").status_code == 404
