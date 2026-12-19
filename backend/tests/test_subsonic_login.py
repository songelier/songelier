"""The OpenSubsonic seam: API keys, logging in and the answer envelope.

Phone apps call `/rest/<method>`; every JSON answer is checked against the
pinned OpenSubsonic schema (`subsonic_schema.py`).
"""

import hashlib
import xml.etree.ElementTree as ET

import pytest
from conftest import BASE_URL, PASSWORD, AddMember, log_in, other_device
from fastapi.testclient import TestClient
from opensubsonic_client import Client
from opensubsonic_client.api.system import token_info
from subsonic_schema import assert_conforms, call, failure, make_key, schema_paths

from songelier import subsonic

XMLNS = "{http://subsonic.org/restapi}"


def test_a_member_makes_an_api_key_and_a_phone_app_logs_in_with_it(
    miles: TestClient,
) -> None:
    response = miles.post("/api/me/api-keys", json={"name": " Miles's iPhone "})
    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Miles's iPhone"
    assert created["last_used_at"] is None
    assert len(created["key"]) >= 40

    answer = call(miles, "ping", apiKey=created["key"])

    assert answer["status"] == "ok"
    assert answer["openSubsonic"] is True
    assert answer["version"] == "1.16.1"
    assert answer["type"] == "songelier"
    (listed,) = miles.get("/api/me/api-keys").json()
    assert "key" not in listed
    assert listed["id"] == created["id"]
    assert listed["last_used_at"] is not None


def test_answers_are_xml_unless_json_is_asked_for(miles: TestClient) -> None:
    key = make_key(miles)

    response = miles.get("/rest/getLicense", params={"apiKey": key})

    assert response.headers["content-type"].startswith("text/xml")
    root = ET.fromstring(response.text)
    assert root.tag == f"{XMLNS}subsonic-response"
    assert root.attrib["status"] == "ok"
    assert root.attrib["openSubsonic"] == "true"
    license_ = root.find(f"{XMLNS}license")
    assert license_ is not None and license_.attrib["valid"] == "true"


def test_methods_answer_with_view_and_as_a_form_post(miles: TestClient) -> None:
    key = make_key(miles)

    by_view = miles.get("/rest/ping.view", params={"apiKey": key, "f": "json"})
    by_post = miles.post("/rest/tokenInfo", data={"apiKey": key, "f": "json"})

    assert assert_conforms("ping", by_view)["status"] == "ok"
    answer = assert_conforms("tokenInfo", by_post, "post")
    assert answer["tokenInfo"] == {"username": "miles"}


def test_the_server_lists_its_extensions_to_anyone(client: TestClient) -> None:
    answer = call(client, "getOpenSubsonicExtensions")

    assert answer["status"] == "ok"
    assert {e["name"] for e in answer["openSubsonicExtensions"]} == {
        "apiKeyAuthentication",
        "formPost",
    }


def test_token_info_names_the_member(miles: TestClient) -> None:
    maud = other_device(miles, "maud")
    key = make_key(maud, "Maud's iPad")

    answer = call(miles, "tokenInfo", apiKey=key)

    assert answer["tokenInfo"] == {"username": "maud"}


def as_token(key: str, salt: str = "c19b2d") -> dict[str, str]:
    return {"t": hashlib.md5((key + salt).encode()).hexdigest(), "s": salt}


@pytest.mark.parametrize(
    "password",
    [
        lambda key: {"p": key},
        lambda key: {"p": "enc:" + key.encode().hex()},
        as_token,
    ],
    ids=["plain", "hex", "token"],
)
def test_a_phone_app_logs_in_with_the_username_and_a_key_as_the_password(
    miles: TestClient, password
) -> None:
    key = make_key(miles)

    answer = call(miles, "tokenInfo", u="Miles", **password(key))

    assert answer["status"] == "ok"
    assert answer["tokenInfo"] == {"username": "miles"}
    (listed,) = miles.get("/api/me/api-keys").json()
    assert listed["last_used_at"] is not None


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"u": "miles", "p": PASSWORD}, 40),
        ({"u": "miles", **as_token(PASSWORD)}, 40),
        ({"u": "miles", "p": "enc:not-hex"}, 40),
        ({"u": "maud", "p": "KEY"}, 40),
        ({"u": "nobody", "p": "KEY"}, 40),
        ({"apiKey": "KEY", "u": "miles"}, 43),
        ({"apiKey": "not-a-key"}, 44),
        ({"u": "miles", "t": "KEY"}, 10),
        ({}, 10),
    ],
)
def test_other_ways_of_logging_in_are_refused(
    miles: TestClient, params: dict[str, str], code: int
) -> None:
    """Miles's own password never works, nor his key with another username."""
    key = make_key(miles)
    params = {k: (key if v == "KEY" else v) for k, v in params.items()}

    error = failure(miles, "ping", **params)

    assert error["code"] == code
    if code in (40, 44):
        assert "Settings" in error["message"]
        assert error["helpUrl"] == f"{BASE_URL}/settings"


def test_get_user_describes_the_member_and_what_a_phone_may_do(
    miles: TestClient,
) -> None:
    key = make_key(miles)

    answer = call(miles, "getUser", apiKey=key, username="Miles")

    user = answer["user"]
    assert user["username"] == "miles"
    assert user["adminRole"] is True
    assert user["streamRole"] and user["downloadRole"] and user["playlistRole"]
    assert not user["settingsRole"] and not user["uploadRole"]


def test_only_admins_look_up_other_members(miles: TestClient) -> None:
    admin_key = make_key(miles)
    maud_key = make_key(other_device(miles, "maud"), "Maud's iPad")

    refused = failure(miles, "getUser", apiKey=maud_key, username="miles")
    assert refused["code"] == 50
    answer = call(miles, "getUser", apiKey=admin_key, username="maud")
    assert answer["user"]["username"] == "maud"
    assert answer["user"]["adminRole"] is False
    missing = failure(miles, "getUser", apiKey=admin_key, username="nobody")
    assert missing["code"] == 70


def test_a_revoked_key_stops_working_at_once(miles: TestClient) -> None:
    key = make_key(miles)
    (listed,) = miles.get("/api/me/api-keys").json()

    assert miles.delete(f"/api/me/api-keys/{listed['id']}").status_code == 204

    assert miles.get("/api/me/api-keys").json() == []
    assert failure(miles, "ping", apiKey=key)["code"] == 44


def test_members_see_and_revoke_only_their_own_keys(miles: TestClient) -> None:
    make_key(miles)
    (theirs,) = miles.get("/api/me/api-keys").json()
    maud = other_device(miles, "maud")

    assert maud.get("/api/me/api-keys").json() == []
    assert maud.delete(f"/api/me/api-keys/{theirs['id']}").status_code == 404
    assert len(miles.get("/api/me/api-keys").json()) == 1


def test_keys_need_a_name_and_a_login(miles: TestClient, client: TestClient) -> None:
    assert miles.post("/api/me/api-keys", json={"name": "  "}).status_code == 422
    miles.delete("/api/session")
    assert miles.get("/api/me/api-keys").status_code == 401


def test_an_unknown_method_is_refused(miles: TestClient) -> None:
    key = make_key(miles)

    response = miles.get("/rest/getChatMessages", params={"apiKey": key, "f": "json"})

    assert response.status_code == 404
    answer = response.json()["subsonic-response"]
    assert answer["status"] == "failed"
    assert answer["error"]["code"] == 0


def test_every_implemented_method_is_in_the_schema() -> None:
    paths = schema_paths()
    assert [
        m for m in subsonic.implemented_methods() if f"/rest/{m}" not in paths
    ] == []


def test_a_client_generated_from_the_schema_can_use_the_server(
    miles: TestClient,
) -> None:
    key = make_key(miles)
    phone = TestClient(miles.app, base_url=BASE_URL)
    phone.params = {"apiKey": key, "f": "json", "v": "1.16.1", "c": "tests"}
    client = Client(base_url=BASE_URL, raise_on_unexpected_status=True)
    client.set_httpx_client(phone)

    response = token_info.sync_detailed(client=client)

    assert response.status_code == 200
    assert response.parsed is not None
    answer = response.parsed.to_dict()["subsonic-response"]
    assert answer["status"] == "ok"
    assert answer["tokenInfo"]["username"] == "miles"


def test_a_username_with_a_capital_letter_is_its_owners(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("miles")
    add_member("Maud")
    log_in(client, "maud")
    key = make_key(client)

    for username in ("Maud", "maud"):
        user = call(client, "getUser", apiKey=key, username=username)["user"]
        assert user["username"] == "Maud"
        call(client, "getPlaylists", apiKey=key, username=username)
