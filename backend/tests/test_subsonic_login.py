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
    michael: TestClient,
) -> None:
    response = michael.post("/api/me/api-keys", json={"name": " Michael's iPhone "})
    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Michael's iPhone"
    assert created["last_used_at"] is None
    assert len(created["key"]) >= 40

    answer = call(michael, "ping", apiKey=created["key"])

    assert answer["status"] == "ok"
    assert answer["openSubsonic"] is True
    assert answer["version"] == "1.16.1"
    assert answer["type"] == "songelier"
    (listed,) = michael.get("/api/me/api-keys").json()
    assert "key" not in listed
    assert listed["id"] == created["id"]
    assert listed["last_used_at"] is not None


def test_answers_are_xml_unless_json_is_asked_for(michael: TestClient) -> None:
    key = make_key(michael)

    response = michael.get("/rest/getLicense", params={"apiKey": key})

    assert response.headers["content-type"].startswith("text/xml")
    root = ET.fromstring(response.text)
    assert root.tag == f"{XMLNS}subsonic-response"
    assert root.attrib["status"] == "ok"
    assert root.attrib["openSubsonic"] == "true"
    license_ = root.find(f"{XMLNS}license")
    assert license_ is not None and license_.attrib["valid"] == "true"


def test_methods_answer_with_view_and_as_a_form_post(michael: TestClient) -> None:
    key = make_key(michael)

    by_view = michael.get("/rest/ping.view", params={"apiKey": key, "f": "json"})
    by_post = michael.post("/rest/tokenInfo", data={"apiKey": key, "f": "json"})

    assert assert_conforms("ping", by_view)["status"] == "ok"
    answer = assert_conforms("tokenInfo", by_post, "post")
    assert answer["tokenInfo"] == {"username": "michael"}


def test_the_server_lists_its_extensions_to_anyone(client: TestClient) -> None:
    answer = call(client, "getOpenSubsonicExtensions")

    assert answer["status"] == "ok"
    assert {e["name"] for e in answer["openSubsonicExtensions"]} == {
        "apiKeyAuthentication",
        "formPost",
    }


def test_token_info_names_the_member(michael: TestClient) -> None:
    mette = other_device(michael, "mette")
    key = make_key(mette, "Mette's iPad")

    answer = call(michael, "tokenInfo", apiKey=key)

    assert answer["tokenInfo"] == {"username": "mette"}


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
    michael: TestClient, password
) -> None:
    key = make_key(michael)

    answer = call(michael, "tokenInfo", u="Michael", **password(key))

    assert answer["status"] == "ok"
    assert answer["tokenInfo"] == {"username": "michael"}
    (listed,) = michael.get("/api/me/api-keys").json()
    assert listed["last_used_at"] is not None


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"u": "michael", "p": PASSWORD}, 40),
        ({"u": "michael", **as_token(PASSWORD)}, 40),
        ({"u": "michael", "p": "enc:not-hex"}, 40),
        ({"u": "mette", "p": "KEY"}, 40),
        ({"u": "nobody", "p": "KEY"}, 40),
        ({"apiKey": "KEY", "u": "michael"}, 43),
        ({"apiKey": "not-a-key"}, 44),
        ({"u": "michael", "t": "KEY"}, 10),
        ({}, 10),
    ],
)
def test_other_ways_of_logging_in_are_refused(
    michael: TestClient, params: dict[str, str], code: int
) -> None:
    """Michael's own password never works, nor his key with another username."""
    key = make_key(michael)
    params = {k: (key if v == "KEY" else v) for k, v in params.items()}

    error = failure(michael, "ping", **params)

    assert error["code"] == code
    if code in (40, 44):
        assert "Settings" in error["message"]
        assert error["helpUrl"] == f"{BASE_URL}/settings"


def test_get_user_describes_the_member_and_what_a_phone_may_do(
    michael: TestClient,
) -> None:
    key = make_key(michael)

    answer = call(michael, "getUser", apiKey=key, username="Michael")

    user = answer["user"]
    assert user["username"] == "michael"
    assert user["adminRole"] is True
    assert user["streamRole"] and user["downloadRole"] and user["playlistRole"]
    assert not user["settingsRole"] and not user["uploadRole"]


def test_only_admins_look_up_other_members(michael: TestClient) -> None:
    admin_key = make_key(michael)
    mette_key = make_key(other_device(michael, "mette"), "Mette's iPad")

    refused = failure(michael, "getUser", apiKey=mette_key, username="michael")
    assert refused["code"] == 50
    answer = call(michael, "getUser", apiKey=admin_key, username="mette")
    assert answer["user"]["username"] == "mette"
    assert answer["user"]["adminRole"] is False
    missing = failure(michael, "getUser", apiKey=admin_key, username="nobody")
    assert missing["code"] == 70


def test_a_revoked_key_stops_working_at_once(michael: TestClient) -> None:
    key = make_key(michael)
    (listed,) = michael.get("/api/me/api-keys").json()

    assert michael.delete(f"/api/me/api-keys/{listed['id']}").status_code == 204

    assert michael.get("/api/me/api-keys").json() == []
    assert failure(michael, "ping", apiKey=key)["code"] == 44


def test_members_see_and_revoke_only_their_own_keys(michael: TestClient) -> None:
    make_key(michael)
    (theirs,) = michael.get("/api/me/api-keys").json()
    mette = other_device(michael, "mette")

    assert mette.get("/api/me/api-keys").json() == []
    assert mette.delete(f"/api/me/api-keys/{theirs['id']}").status_code == 404
    assert len(michael.get("/api/me/api-keys").json()) == 1


def test_keys_need_a_name_and_a_login(michael: TestClient, client: TestClient) -> None:
    assert michael.post("/api/me/api-keys", json={"name": "  "}).status_code == 422
    michael.delete("/api/session")
    assert michael.get("/api/me/api-keys").status_code == 401


def test_an_unknown_method_is_refused(michael: TestClient) -> None:
    key = make_key(michael)

    response = michael.get("/rest/getChatMessages", params={"apiKey": key, "f": "json"})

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
    michael: TestClient,
) -> None:
    key = make_key(michael)
    phone = TestClient(michael.app, base_url=BASE_URL)
    phone.params = {"apiKey": key, "f": "json", "v": "1.16.1", "c": "tests"}
    client = Client(base_url=BASE_URL, raise_on_unexpected_status=True)
    client.set_httpx_client(phone)

    response = token_info.sync_detailed(client=client)

    assert response.status_code == 200
    assert response.parsed is not None
    answer = response.parsed.to_dict()["subsonic-response"]
    assert answer["status"] == "ok"
    assert answer["tokenInfo"]["username"] == "michael"


def test_a_username_with_a_capital_letter_is_its_owners(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("michael")
    add_member("Mette")
    log_in(client, "mette")
    key = make_key(client)

    for username in ("Mette", "mette"):
        user = call(client, "getUser", apiKey=key, username=username)["user"]
        assert user["username"] == "Mette"
        call(client, "getPlaylists", apiKey=key, username=username)
