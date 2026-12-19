"""The most API keys one Member may have (SONGELIER_MAX_API_KEYS). Whether a key
works is checked the way a phone app finds out: by logging in."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest
from conftest import BASE_URL, log_in
from fastapi.testclient import TestClient
from subsonic_schema import call, make_key

from songelier.app import create_app
from songelier.settings import ENV_PREFIX, Settings, SettingsError

FULL = (
    "You have 3 keys, the most allowed."
    " Revoke one you no longer use before making another."
)


@contextmanager
def capped(settings: Settings, most: int) -> Iterator[TestClient]:
    """The app on the same data with this cap, and miles logged in."""
    app = create_app(replace(settings, max_api_keys=most))
    with TestClient(app, base_url=BASE_URL) as client:
        log_in(client, "miles")
        yield client


def works(client: TestClient, key: str) -> bool:
    return call(client, "ping", apiKey=key)["status"] == "ok"


def key_ids(client: TestClient) -> list[int]:
    return [k["id"] for k in client.get("/api/me/api-keys").json()]


def test_a_member_at_the_cap_gets_no_more_keys(
    miles: TestClient, settings: Settings
) -> None:
    with capped(settings, 3) as client:
        for n in range(3):
            make_key(client, f"Phone {n}")

        refused = client.post("/api/me/api-keys", json={"name": "One more"})

        assert refused.status_code == 400
        assert refused.json()["detail"] == FULL
        assert len(key_ids(client)) == 3


def test_the_cap_is_per_member(miles: TestClient, settings: Settings) -> None:
    with capped(settings, 1) as client:
        make_key(client)
        maud = TestClient(client.app, base_url=BASE_URL)
        log_in(maud, "maud")

        assert make_key(maud, "Maud's iPhone")
        refused = client.post("/api/me/api-keys", json={"name": "One more"})
        assert refused.json()["detail"].startswith("You have 1 key, the most allowed.")


def test_revoking_one_makes_room(miles: TestClient, settings: Settings) -> None:
    with capped(settings, 3) as client:
        for n in range(3):
            make_key(client, f"Phone {n}")

        client.delete(f"/api/me/api-keys/{key_ids(client)[0]}")

        assert make_key(client, "A new phone")


def test_keys_over_a_lower_cap_keep_working(
    miles: TestClient, settings: Settings
) -> None:
    keys = [make_key(miles, f"Phone {n}") for n in range(4)]

    with capped(settings, 2) as client:
        refused = client.post("/api/me/api-keys", json={"name": "One more"})
        assert refused.json()["detail"] == (
            "You have 4 keys, and 2 is the most allowed."
            " Revoke one you no longer use before making another."
        )
        assert all(works(client, key) for key in keys)

        for key_id in key_ids(client)[:2]:
            client.delete(f"/api/me/api-keys/{key_id}")
        assert client.post("/api/me/api-keys", json={"name": "Two"}).status_code == 400

        client.delete(f"/api/me/api-keys/{key_ids(client)[0]}")
        assert make_key(client, "A new phone")


def test_features_tell_the_web_app_the_cap(
    miles: TestClient, settings: Settings
) -> None:
    assert miles.get("/api/features").json()["max_api_keys"] == 20
    with capped(settings, 5) as client:
        assert client.get("/api/features").json()["max_api_keys"] == 5


def test_the_setting_is_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings.from_env().max_api_keys == 20
    monkeypatch.setenv(ENV_PREFIX + "MAX_API_KEYS", "5")
    assert Settings.from_env().max_api_keys == 5


@pytest.mark.parametrize("most", ["0", "-1"])
def test_a_cap_below_one_is_refused_at_the_start(
    monkeypatch: pytest.MonkeyPatch, most: str
) -> None:
    monkeypatch.setenv(ENV_PREFIX + "MAX_API_KEYS", most)
    with pytest.raises(SettingsError, match="MAX_API_KEYS needs to be at least 1"):
        Settings.from_env()
