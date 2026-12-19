"""The HTTP API seam: finding a cover online for an Album (ADR-0006).

The outside services are faked: MusicBrainz answers with canned editions, and
the Cover Art Archive with images made here. The chosen cover is saved
like any uploaded picture (see test_replace_artwork).
"""

import io
import json
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import (
    BASE_URL,
    JPEG,
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    log_in,
    upload,
)
from fastapi.testclient import TestClient
from PIL import Image

from songelier.app import create_app
from songelier.music.covers import CoverFinder, NotFound, Unavailable, user_agent
from songelier.settings import ENV_PREFIX, Settings

MUSICBRAINZ = "https://musicbrainz.org/ws/2/release/"
ARCHIVE = "https://coverartarchive.org"


def make_image(width: int, height: int, format: str) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), (width % 256, 51, 85)).save(out, format)
    return out.getvalue()


class FakeWeb:
    """Answers the requests the cover search makes, and records them."""

    def __init__(self, releases: list[tuple[str, str]], images: dict[str, bytes]):
        # Search results, best first: (release id, release group id).
        self.releases = releases
        # Cover Art Archive paths, such as "release/r1", and their images.
        self.images = images
        self.asked: list[str] = []
        self.down = False

    def fetch(self, url: str) -> bytes:
        self.asked.append(url)
        if self.down:
            raise Unavailable(url)
        if url.startswith(MUSICBRAINZ):
            return json.dumps(
                {
                    "releases": [
                        {"id": r, "score": 100, "release-group": {"id": g}}
                        for r, g in self.releases
                    ]
                }
            ).encode()
        path = url.removeprefix(ARCHIVE + "/").removesuffix("/front-1200")
        if path in self.images:
            return self.images[path]
        raise NotFound(url)

    def query(self) -> str:
        url = next(u for u in self.asked if u.startswith(MUSICBRAINZ))
        return parse_qs(urlsplit(url).query)["query"][0]


def use(client: TestClient, web: FakeWeb) -> None:
    client.app.state.covers = CoverFinder(web.fetch, pause=0)  # type: ignore[attr-defined]


def search(client: TestClient, album: str, artist: str | None) -> list[dict]:
    response = client.post(
        "/api/covers/search", json={"artist": artist, "album": album}
    )
    assert response.status_code == 200, response.text
    return response.json()["covers"]


def test_candidates_come_largest_first_and_can_be_previewed(
    miles: TestClient,
) -> None:
    small, large = make_image(600, 600, "JPEG"), make_image(1200, 1200, "PNG")
    web = FakeWeb(
        releases=[("r1", "g1"), ("r2", "g1"), ("r3", "g1"), ("r4", "g1")],
        # The album's own pick is also one edition's cover: shown once.
        images={"release-group/g1": small, "release/r2": small, "release/r3": large},
    )
    use(miles, web)

    covers = search(miles, "Brothers in Arms", "Dire Straits")

    assert [(c["width"], c["height"]) for c in covers] == [(1200, 1200), (600, 600)]
    assert web.query() == 'release:"Brothers in Arms" AND artist:"Dire Straits"'
    preview = miles.get(f"/api/covers/{covers[0]['id']}")
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "image/png"
    assert preview.content == large


def test_a_cover_larger_than_1200_pixels_is_made_smaller(miles: TestClient) -> None:
    use(miles, FakeWeb([("r1", "g1")], {"release/r1": make_image(2400, 1800, "JPEG")}))

    [cover] = search(miles, "Making Movies", "Dire Straits")

    assert (cover["width"], cover["height"]) == (1200, 900)
    image = miles.get(f"/api/covers/{cover['id']}").content
    assert Image.open(io.BytesIO(image)).size == (1200, 900)


def test_a_large_cover_that_is_damaged_is_left_out(miles: TestClient) -> None:
    large = make_image(2400, 1800, "JPEG")
    use(miles, FakeWeb([("r1", "g1")], {"release/r1": large[: len(large) // 2]}))

    assert search(miles, "Love over Gold", "Dire Straits") == []


def test_a_compilation_is_searched_by_album_alone_and_quotes_are_kept(
    miles: TestClient,
) -> None:
    web = FakeWeb([], {})
    use(miles, web)

    assert search(miles, 'Now That\'s What I Call "Music"', None) == []
    assert web.query() == 'release:"Now That\'s What I Call \\"Music\\""'


def test_pictures_that_are_not_jpeg_or_png_are_left_out(miles: TestClient) -> None:
    use(miles, FakeWeb([("r1", "g1")], {"release/r1": b"GIF89a not a cover"}))

    assert search(miles, "Communiqué", "Dire Straits") == []


def test_an_unreachable_service_is_said_plainly(miles: TestClient) -> None:
    web = FakeWeb([], {})
    web.down = True
    use(miles, web)

    response = miles.post(
        "/api/covers/search", json={"artist": "Dire Straits", "album": "Alchemy"}
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Can't reach MusicBrainz right now. Try again later, or choose a picture."
    )
    # Asked again a few times first: MusicBrainz is often busy for a moment.
    assert len(web.asked) == 4


def test_a_search_needs_an_album_and_a_cover_must_be_one_found(
    miles: TestClient,
) -> None:
    use(miles, FakeWeb([], {}))

    blank = miles.post("/api/covers/search", json={"artist": "X", "album": "  "})
    assert blank.status_code == 422
    assert miles.get("/api/covers/nonsense").status_code == 404


def test_searching_needs_a_login(client: TestClient) -> None:
    response = client.post("/api/covers/search", json={"album": "Alchemy"})
    assert response.status_code == 401


def test_requests_name_the_app_and_its_contact() -> None:
    assert user_agent(None).startswith("Songelier/")
    assert user_agent("someone@example.org").endswith(" ( someone@example.org )")


@contextmanager
def search_off(settings: Settings) -> Iterator[TestClient]:
    """The app on the same data with cover search off, and miles logged in."""
    app = create_app(replace(settings, cover_search=False))
    with TestClient(app, base_url=BASE_URL) as client:
        log_in(client, "miles")
        yield client


def test_with_the_search_off_nothing_goes_out(
    miles: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    went_out: list[object] = []

    def urlopen(*args: object, **kwargs: object) -> None:
        went_out.append(args)
        raise AssertionError("a request went out")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with search_off(settings) as client:
        searched = client.post(
            "/api/covers/search", json={"artist": "Dire Straits", "album": "Alchemy"}
        )
        previewed = client.get("/api/covers/any")
        features = client.get("/api/features").json()

    for refused in (searched, previewed):
        assert refused.status_code == 400
        assert refused.json()["detail"] == "Cover search is off on this server."
    assert features["cover_search"] is False
    assert went_out == []


def test_with_the_search_off_a_cover_can_still_be_chosen(
    miles: TestClient, settings: Settings, make_audio: AudioFactory
) -> None:
    with search_off(settings) as client:
        upload(client, make_audio("mp3", **WALK_OF_LIFE))
        add_all(client)
        ids = [t["id"] for t in client.get("/api/collection").json()["tracks"]]

        response = client.post(
            "/api/collection/artwork",
            data={"track_ids": [str(i) for i in ids]},
            files={"image": ("cover.jpg", JPEG, "image/jpeg")},
        )

        assert response.status_code == 202, response.text
        assert client.get(f"/api/tracks/{ids[0]}/artwork").content == JPEG


def test_the_search_is_on_unless_the_settings_say_false(
    miles: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert miles.get("/api/features").json()["cover_search"] is True
    assert Settings.from_env().cover_search is True
    monkeypatch.setenv(ENV_PREFIX + "COVER_SEARCH", "false")
    assert Settings.from_env().cover_search is False
