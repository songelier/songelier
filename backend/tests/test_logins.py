"""The HTTP API seam: where a Member is logged in, and logging out elsewhere."""

from datetime import timedelta

import pytest
from conftest import BASE_URL, AddMember, log_in, make_link, use_link
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from subsonic_schema import call, make_key

from songelier.people.devices import describe
from songelier.storage.models import KnownBrowser, LoginSession, utcnow

APPLE = "AppleWebKit/605.1.15 (KHTML, like Gecko)"
CHROME = "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0"
IPHONE = (
    f"Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) {APPLE}"
    " Version/26.1 Mobile/15E148 Safari/604.1"
)
MAC = f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) {APPLE} Version/26.1 Safari/605"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def device(client: TestClient, username: str, user_agent: str) -> TestClient:
    """Another browser, where the Member is logged in."""
    other = TestClient(
        client.app, base_url=BASE_URL, headers={"User-Agent": user_agent}
    )
    log_in(other, username)
    return other


def logins(client: TestClient) -> list[dict]:
    response = client.get("/api/me/logins")
    assert response.status_code == 200, response.text
    return response.json()


def used(client: TestClient, device: str, ago: timedelta) -> None:
    """As if this device was last used this long ago."""
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(
            update(LoginSession)
            .where(LoginSession.device == device)
            .values(last_used_at=utcnow() - ago)
        )
        db.commit()


@pytest.fixture
def mac(client: TestClient, add_member: AddMember) -> TestClient:
    add_member("michael")
    add_member("mette")
    return device(client, "mette", MAC)


def test_a_member_sees_where_they_are_logged_in(
    client: TestClient, mac: TestClient
) -> None:
    device(client, "mette", IPHONE)
    device(client, "mette", f"{WINDOWS} {CHROME} Safari/537.36")
    device(client, "michael", IPHONE)
    used(client, "Safari on iPhone", timedelta(days=3))
    used(client, "Chrome on Windows", timedelta(hours=1))
    used(client, "Safari on Mac", timedelta(minutes=4))

    here, *others = logins(mac)

    assert (here["device"], here["here"]) == ("Safari on Mac", True)
    assert [(o["device"], o["here"]) for o in others] == [
        ("Chrome on Windows", False),
        ("Safari on iPhone", False),
    ]
    assert set(here) == {"id", "device", "last_used_at", "here"}


def test_one_device_is_logged_out_at_once(client: TestClient, mac: TestClient) -> None:
    iphone = device(client, "mette", IPHONE)
    windows = device(client, "mette", WINDOWS)
    (login,) = [x for x in logins(mac) if x["device"] == "Safari on iPhone"]

    assert mac.delete(f"/api/me/logins/{login['id']}").status_code == 204

    assert iphone.get("/api/me").status_code == 401
    assert windows.get("/api/me").status_code == 200
    again = mac.delete(f"/api/me/logins/{login['id']}")
    assert again.status_code == 404
    assert again.json()["detail"] == "That device is logged out already."


def test_all_others_are_logged_out(client: TestClient, mac: TestClient) -> None:
    iphone = device(client, "mette", IPHONE)
    michael = device(client, "michael", IPHONE)
    key = make_key(mac)

    assert mac.post("/api/me/logins/log-out-others").status_code == 204

    assert iphone.get("/api/me").status_code == 401
    assert [x["here"] for x in logins(mac)] == [True]
    assert michael.get("/api/me").status_code == 200
    assert call(client, "ping", apiKey=key)["status"] == "ok"
    # Those browsers aren't known for her any more.
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        known = select(func.count()).where(KnownBrowser.member_id == 2)
        assert db.scalar(known) == 1


def test_nobody_ends_another_members_login(client: TestClient, mac: TestClient) -> None:
    michael = device(client, "michael", IPHONE)
    (hers,) = logins(mac)

    assert michael.delete(f"/api/me/logins/{hers['id']}").status_code == 404
    assert mac.get("/api/me").status_code == 200


def test_logging_in_again_replaces_the_login_of_this_browser(
    client: TestClient, mac: TestClient
) -> None:
    log_in(mac, "mette")
    assert len(logins(mac)) == 1

    # Also when it was someone else's, such as an Admin trying a link.
    michael = device(client, "michael", IPHONE)
    link = make_link(michael, "mette")
    assert use_link(michael, link).status_code == 200
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.scalars(select(LoginSession.member_id)).all() == [2]


def test_a_login_that_ran_out_is_not_listed(
    client: TestClient, mac: TestClient
) -> None:
    device(client, "mette", IPHONE)
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(
            update(LoginSession)
            .where(LoginSession.device == "Safari on iPhone")
            .values(expires_at=utcnow())
        )
        db.commit()

    assert [x["device"] for x in logins(mac)] == ["Safari on Mac"]


def test_a_login_from_before_gets_its_device_when_used(
    client: TestClient, mac: TestClient
) -> None:
    iphone = device(client, "mette", IPHONE)
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(LoginSession).values(device=None, last_used_at=None))
        db.commit()

    assert [x["device"] for x in logins(mac)] == ["Safari on Mac", "Unknown device"]
    assert iphone.get("/api/me").status_code == 200
    assert [x["device"] for x in logins(mac)] == ["Safari on Mac", "Safari on iPhone"]


def test_the_list_holds_nothing_to_log_in_with(mac: TestClient) -> None:
    token = mac.cookies["__Host-session"]
    with Session(mac.app.state.engine) as db:  # type: ignore[attr-defined]
        stored = db.scalar(select(LoginSession.token_hash))

    answer = mac.get("/api/me/logins").text

    assert stored is not None
    assert token not in answer
    assert stored[:16] not in answer


@pytest.mark.parametrize(
    ("user_agent", "name"),
    [
        (IPHONE, "Safari on iPhone"),
        (IPHONE.replace("Version/26.1", "CriOS/143.0"), "Chrome on iPhone"),
        (IPHONE.replace("Version/26.1", "FxiOS/145.0"), "Firefox on iPhone"),
        (MAC, "Safari on Mac"),
        (f"{WINDOWS} {CHROME} Safari/537.36", "Chrome on Windows"),
        (f"{WINDOWS} {CHROME} Safari/537.36 Edg/143.0", "Edge on Windows"),
        (
            f"Mozilla/5.0 (Linux; Android 10; K) {CHROME} Mobile Safari/537.36",
            "Chrome on Android",
        ),
        (
            "Mozilla/5.0 (X11; Linux x86_64; rv:145.0) Gecko/20100101 Firefox/145.0",
            "Firefox on Linux",
        ),
        ("curl/8.7.1", "Unknown browser"),
        ("", "Unknown browser"),
        (None, "Unknown browser"),
    ],
)
def test_browsers_get_a_name_people_know(user_agent: str | None, name: str) -> None:
    assert describe(user_agent) == name
