"""The HTTP API seam: how often someone may try to log in, and that nobody can
keep a Member out by trying."""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from conftest import BASE_URL, PASSWORD, AddMember, log_in, make_link, use_link
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from songelier.people.members import create_member, find_member
from songelier.storage.models import FailedLogin, KnownBrowser, utcnow

KNOWN = "__Host-browser"


def browser(client: TestClient, address: str = "203.0.113.9") -> TestClient:
    """Another browser, at this address."""
    return TestClient(client.app, base_url=BASE_URL, client=(address, 50000))


def tries(
    client: TestClient, username: str = "mette", password: str = "wrong guess"
) -> Response:
    return client.post(
        "/api/session", json={"username": username, "password": password}
    )


def fail(client: TestClient, times: int, username: str = "mette") -> None:
    for _ in range(times):
        assert tries(client, username).status_code == 401


def db(client: TestClient) -> Session:
    return Session(client.app.state.engine)  # type: ignore[attr-defined]


def make_older(client: TestClient, by: timedelta) -> None:
    """As if the failed logins so far were this much longer ago."""
    with db(client) as session:
        for failed in session.scalars(select(FailedLogin)):
            failed.at -= by
        session.commit()


def fail_from_everywhere(client: TestClient, username: str = "mette") -> None:
    """As many wrong passwords as unknown browsers get in a day."""
    for n in range(20):
        fail(browser(client, f"198.51.100.{n}"), 5, username)


@pytest.fixture
def mette(client: TestClient, add_member: AddMember) -> TestClient:
    """A browser at home, where mette logged in and out again."""
    add_member("michael")
    add_member("mette")
    home = browser(client, "192.0.2.1")
    log_in(home, "mette")
    assert home.delete("/api/session").status_code == 204
    return home


def test_a_stranger_cannot_lock_a_member_out(
    client: TestClient, mette: TestClient
) -> None:
    fail_from_everywhere(client)
    # Other browsers are held up, also where the Member is.
    assert tries(browser(client, "192.0.2.1")).status_code == 429

    log_in(mette, "mette")


def test_a_known_browser_has_a_limit_of_its_own(
    client: TestClient, mette: TestClient
) -> None:
    fail(mette, 5)

    blocked = tries(mette, password=PASSWORD)

    assert blocked.status_code == 429
    assert 14 * 60 < int(blocked.headers["Retry-After"]) <= 15 * 60
    assert blocked.json()["detail"] == (
        "Too many failed logins. Try again in 15 minutes."
    )
    log_in(browser(client), "mette")  # others aren't held up by it
    make_older(client, timedelta(minutes=15))
    log_in(mette, "mette")


def test_a_browser_is_known_only_to_those_who_logged_in_there(
    client: TestClient, mette: TestClient
) -> None:
    fail_from_everywhere(client, "michael")
    assert tries(mette, "michael", PASSWORD).status_code == 429

    # Several Members may share one.
    use_link(mette, make_link(admin(client), "michael"), "a new secret")
    fail_from_everywhere(client, "mette")
    log_in(mette, "michael", "a new secret")
    log_in(mette, "mette")


def admin(client: TestClient) -> TestClient:
    """A browser with another Admin, to make links."""
    with db(client) as session:
        if find_member(session, "anna") is None:
            create_member(session, "anna", PASSWORD, admin=True)
            session.commit()
    device = browser(client, "192.0.2.200")
    log_in(device, "anna")
    return device


def test_five_tries_for_a_username_then_a_wait(
    client: TestClient, mette: TestClient
) -> None:
    stranger = browser(client)
    fail(stranger, 5)
    assert tries(stranger, " METTE ", PASSWORD).status_code == 429

    log_in(browser(client, "203.0.113.10"), "mette")  # elsewhere
    log_in(stranger, "michael")  # or someone else

    make_older(client, timedelta(minutes=15))
    log_in(stranger, "mette")


def test_twenty_tries_a_day_from_one_address(
    client: TestClient, mette: TestClient
) -> None:
    """So that one address can't use up what all have together."""
    stranger = browser(client)
    for _ in range(4):
        fail(stranger, 5)
        make_older(client, timedelta(minutes=15))

    blocked = tries(stranger)

    assert blocked.status_code == 429
    assert blocked.json()["detail"] == (
        "Too many failed logins. Try again in 23 hours, or choose a new password"
        " with a link to get in now."
    )
    make_older(client, timedelta(days=1))
    fail(stranger, 1)


def test_one_address_tries_few_usernames(client: TestClient, mette: TestClient) -> None:
    for n in range(20):
        fail(browser(client), 1, f"guess{n}")

    assert tries(browser(client), "mette", PASSWORD).status_code == 429


@pytest.mark.parametrize("username", ["mette", "nobody"])
def test_many_addresses_together_get_a_hundred_tries_a_day(
    client: TestClient, mette: TestClient, username: str
) -> None:
    """Alike for a name that nobody has, or the limit would tell."""
    fail_from_everywhere(client, username)

    refused = tries(browser(client), username)

    assert refused.status_code == 429
    assert "choose a new password with a link" in refused.json()["detail"]


def test_a_link_is_a_way_in_and_makes_the_browser_known(
    client: TestClient, mette: TestClient
) -> None:
    fail_from_everywhere(client)
    phone = browser(client)
    assert tries(phone, "mette", PASSWORD).status_code == 429

    used = use_link(phone, make_link(admin(client), "mette"), "a new secret")

    assert used.status_code == 200
    fail_from_everywhere(client)
    log_in(phone, "mette", "a new secret")


def test_the_right_password_clears_only_its_own_mistakes(
    client: TestClient, mette: TestClient
) -> None:
    stranger = browser(client)
    fail(stranger, 4)
    phone = browser(client, "192.0.2.7")
    fail(phone, 4)

    log_in(phone, "mette")

    fail(phone, 4)
    log_in(phone, "mette")
    fail(stranger, 1)
    assert tries(stranger).status_code == 429


def test_tries_at_the_same_moment_all_count(
    client: TestClient, mette: TestClient
) -> None:
    devices = [browser(client) for _ in range(12)]
    with ThreadPoolExecutor(12) as pool:
        answers = [r.status_code for r in pool.map(tries, devices)]

    assert sorted(answers) == [401] * 5 + [429] * 7


@pytest.mark.parametrize(
    ("first", "second", "same"),
    [
        ("2001:db8:1:2::1", "2001:db8:1:2:ffff::9", True),
        ("2001:db8:1:2::1", "2001:db8:1:3::1", False),
        ("::ffff:203.0.113.9", "203.0.113.9", True),
        ("::ffff:203.0.113.9", "::ffff:203.0.113.10", False),
    ],
)
def test_an_ipv6_network_is_one_address(
    client: TestClient, mette: TestClient, first: str, second: str, same: bool
) -> None:
    fail(browser(client, first), 5)

    expected = 429 if same else 401
    assert tries(browser(client, second)).status_code == expected


def test_changing_the_password_keeps_only_this_browser_known(
    client: TestClient, mette: TestClient
) -> None:
    phone = browser(client)
    log_in(phone, "mette")
    body = {"current_password": PASSWORD, "new_password": "a new secret"}
    assert phone.put("/api/me/password", json=body).status_code == 204

    fail_from_everywhere(client)

    log_in(phone, "mette", "a new secret")
    assert tries(mette, "mette", "a new secret").status_code == 429


def test_logging_out_everywhere_leaves_no_browser_known(
    client: TestClient, mette: TestClient
) -> None:
    make_link(admin(client), "mette", log_out=True)

    with db(client) as session:
        names = session.scalars(
            select(KnownBrowser.member_id).where(KnownBrowser.member_id == 2)
        )
        assert names.all() == []


def test_a_browser_is_forgotten_after_a_year(
    client: TestClient, mette: TestClient
) -> None:
    with db(client) as session:
        session.execute(
            update(KnownBrowser).values(used_at=utcnow() - timedelta(days=366))
        )
        session.commit()
    fail_from_everywhere(client)
    assert tries(mette, "mette", PASSWORD).status_code == 429

    log_in(browser(client), "michael")

    with db(client) as session:
        assert session.scalar(select(func.count()).select_from(KnownBrowser)) == 1


def test_the_cookie_is_safe_and_no_way_in(
    client: TestClient, add_member: AddMember
) -> None:
    add_member("mette")
    device = browser(client)
    cookies = tries(device, "mette", PASSWORD).headers.get_list("set-cookie")
    (cookie,) = [c.lower() for c in cookies if c.startswith(KNOWN + "=")]
    for attribute in ("httponly", "secure", "samesite=lax", "max-age=31536000"):
        assert attribute in cookie
    token = device.cookies[KNOWN]
    with db(client) as session:
        assert session.scalar(select(KnownBrowser.token_hash)) != token

    other = browser(client)
    other.cookies.set(KNOWN, token)
    assert other.get("/api/me").status_code == 401
    # One that the app didn't make isn't taken over.
    planted = browser(client)
    planted.cookies.set(KNOWN, "planted")
    answer = tries(planted, "mette", PASSWORD)
    assert "planted" not in answer.headers["set-cookie"]
    # The same one is kept, and lasts as long again.
    again = tries(device, "mette", PASSWORD)
    assert f"{KNOWN}={token};" in again.headers["set-cookie"]


def test_failed_logins_are_logged_without_what_was_typed(
    client: TestClient, mette: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    stranger = browser(client, "2001:db8::7")
    fail(stranger, 5)
    tries(stranger)
    tries(stranger, "my-secret-typed-as-a-name")

    ours = [
        r.getMessage() for r in caplog.records if r.name == "songelier.people.limits"
    ]

    assert ours == [
        *["Failed login: mette, from 2001:db8::7"] * 5,
        "Login refused after too many failed ones: mette, from 2001:db8::7",
        "Failed login: an unknown username, from 2001:db8::7",
    ]
    assert "wrong guess" not in caplog.text


def test_a_username_has_a_length(client: TestClient) -> None:
    assert tries(client, "x" * 201).status_code == 422
