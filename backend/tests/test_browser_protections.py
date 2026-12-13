"""The HTTP API seam: how the server lets the browser protect Members, from
foreign scripts, from being framed, and from other sites acting for them."""

from dataclasses import replace
from pathlib import Path

import pytest
from conftest import (
    BASE_URL,
    PASSWORD,
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    library,
    upload,
)
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from subsonic_schema import make_key

from songelier.app import create_app
from songelier.people.members import create_member
from songelier.settings import Settings


def app_with(settings: Settings, **changes: object) -> TestClient:
    return TestClient(
        create_app(replace(settings, **changes)),  # type: ignore[arg-type]
        base_url=BASE_URL,
    )


def test_every_answer_tells_the_browser_to_be_strict(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    key = make_key(michael)
    song = library(michael)["tracks"][0]["id"]
    answers = [
        michael.get("/api/me"),
        michael.get(f"/api/tracks/{song}/stream"),
        michael.get("/rest/ping", params={"apiKey": key}),
        michael.get("/nothing/here"),  # 404
        michael.post("/api/session", content=b"x" * 2_000_000),  # 413
        michael.post("/api/session", headers={"Sec-Fetch-Site": "cross-site"}),  # 403
    ]
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(text("DROP TABLE sessions"))
        db.commit()
    crashing = TestClient(michael.app, base_url=BASE_URL, raise_server_exceptions=False)
    answers.append(crashing.get("/api/me", headers={"Cookie": "__Host-session=x"}))

    assert [a.status_code for a in answers] == [200, 200, 200, 404, 413, 403, 500]
    for answer in answers:
        headers = answer.headers
        policy = headers["content-security-policy"]
        assert "default-src 'self'" in policy
        assert "frame-ancestors 'none'" in policy
        assert "unsafe" not in policy
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        assert headers["referrer-policy"] == "same-origin"
        assert headers["cross-origin-resource-policy"] == "same-origin"
        assert headers["strict-transport-security"] == "max-age=31536000"


def test_the_app_itself_is_served_with_the_policy(
    settings: Settings, tmp_path: Path
) -> None:
    (tmp_path / "static").mkdir()
    (tmp_path / "static" / "index.html").write_text("<div id=app></div>")

    with app_with(settings, static_dir=tmp_path / "static") as client:
        page = client.get("/library")

    assert page.text == "<div id=app></div>"
    assert "default-src 'self'" in page.headers["content-security-policy"]


def test_without_https_the_cookie_is_plain_and_https_is_not_demanded(
    settings: Settings,
) -> None:
    with app_with(settings, secure_cookies=False) as client:
        with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
            create_member(db, "anna", PASSWORD)
            db.commit()
        login = client.post(
            "/api/session", json={"username": "anna", "password": PASSWORD}
        )

        names = [c.partition("=")[0] for c in login.headers.get_list("set-cookie")]
        assert sorted(names) == ["browser", "session"]
        assert "strict-transport-security" not in login.headers
        assert client.get("/api/me").status_code == 200


# What browsers say about where a request comes from.
OWN = {"Sec-Fetch-Site": "same-origin", "Origin": BASE_URL}
NEIGHBOUR = {"Sec-Fetch-Site": "same-site", "Origin": "https://b.testserver"}
FOREIGN = {"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"}
# Older browsers send only the Origin.
OLD_OWN = {"Origin": BASE_URL}
OLD_FOREIGN = {"Origin": "https://evil.example"}
# From a sandboxed frame, for example.
NOBODY = {"Origin": "null"}


@pytest.mark.parametrize("headers", [NEIGHBOUR, FOREIGN, OLD_FOREIGN, NOBODY])
def test_other_sites_cannot_act_for_a_member(
    headers: dict[str, str], michael: TestClient
) -> None:
    answers = [
        michael.post("/api/inbox", files={"files": b"x"}, headers=headers),
        michael.patch("/api/me", json={"theme": "dark"}, headers=headers),
        michael.delete("/api/session", headers=headers),
    ]

    assert [a.status_code for a in answers] == [403, 403, 403]
    assert answers[1].json() == {"detail": "This request came from another site."}
    assert michael.get("/api/me").json()["theme"] == "system"


@pytest.mark.parametrize("headers", [OWN, OLD_OWN, {}])
def test_the_app_and_programs_can_act_for_a_member(
    headers: dict[str, str], michael: TestClient
) -> None:
    response = michael.patch("/api/me", json={"theme": "dark"}, headers=headers)

    assert response.status_code == 200


def test_phone_apps_may_come_from_anywhere(michael: TestClient) -> None:
    """They log in with a key in each request, not with the cookie."""
    form = {"apiKey": make_key(michael), "f": "json"}

    answer = michael.post("/rest/ping", data=form, headers=FOREIGN).json()

    assert answer["subsonic-response"]["status"] == "ok"


DOCS = ["/docs", "/redoc", "/openapi.json"]


def test_the_api_docs_are_closed(client: TestClient) -> None:
    assert [client.get(path).status_code for path in DOCS] == [404, 404, 404]


def test_the_api_docs_can_be_opened_for_development(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SONGELIER_API_DOCS", "true")
    assert Settings.from_env().api_docs
    with app_with(settings, api_docs=True) as client:
        answers = [client.get(path) for path in DOCS]

    assert [a.status_code for a in answers] == [200, 200, 200]
    # The page loads its scripts from elsewhere.
    assert "content-security-policy" not in answers[0].headers
