"""The HTTP API seam: finding a cover online for an Album (ticket 26, ADR-0006).

The outside services are faked: MusicBrainz answers with canned editions, and
the Cover Art Archive with images made by ffmpeg. The chosen cover is saved
like any uploaded picture (see test_replace_artwork).
"""

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from songelier.covers import (
    CoverFinder,
    NotFound,
    Unavailable,
    image_size,
    user_agent,
)

MUSICBRAINZ = "https://musicbrainz.org/ws/2/release/"
ARCHIVE = "https://coverartarchive.org"

ImageFactory = Callable[[int, int, str], bytes]


@pytest.fixture
def make_image(tmp_path: Path) -> ImageFactory:
    """A JPEG or PNG of the given size, made with ffmpeg."""

    def make(width: int, height: int, fmt: str) -> bytes:
        out = tmp_path / f"{width}x{height}.{fmt}"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi"]
            + ["-i", f"color=c=0x{width % 256:02x}3355:s={width}x{height}"]
            + ["-frames:v", "1", str(out)],
            check=True,
        )
        return out.read_bytes()

    return make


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
    michael: TestClient, make_image: ImageFactory
) -> None:
    small, large = make_image(600, 600, "jpg"), make_image(1200, 1200, "png")
    web = FakeWeb(
        releases=[("r1", "g1"), ("r2", "g1"), ("r3", "g1"), ("r4", "g1")],
        # The album's own pick is also one edition's cover: shown once.
        images={"release-group/g1": small, "release/r2": small, "release/r3": large},
    )
    use(michael, web)

    covers = search(michael, "Brothers in Arms", "Dire Straits")

    assert [(c["width"], c["height"]) for c in covers] == [(1200, 1200), (600, 600)]
    assert web.query() == 'release:"Brothers in Arms" AND artist:"Dire Straits"'
    preview = michael.get(f"/api/covers/{covers[0]['id']}")
    assert preview.status_code == 200
    assert preview.headers["content-type"] == "image/png"
    assert preview.content == large


def test_a_cover_larger_than_1200_pixels_is_made_smaller(
    michael: TestClient, make_image: ImageFactory
) -> None:
    use(michael, FakeWeb([("r1", "g1")], {"release/r1": make_image(2400, 1800, "jpg")}))

    [cover] = search(michael, "Making Movies", "Dire Straits")

    assert (cover["width"], cover["height"]) == (1200, 900)
    image = michael.get(f"/api/covers/{cover['id']}").content
    assert image_size(image) == (1200, 900)


def test_a_compilation_is_searched_by_album_alone_and_quotes_are_kept(
    michael: TestClient,
) -> None:
    web = FakeWeb([], {})
    use(michael, web)

    assert search(michael, 'Now That\'s What I Call "Music"', None) == []
    assert web.query() == 'release:"Now That\'s What I Call \\"Music\\""'


def test_pictures_that_are_not_jpeg_or_png_are_left_out(michael: TestClient) -> None:
    use(michael, FakeWeb([("r1", "g1")], {"release/r1": b"GIF89a not a cover"}))

    assert search(michael, "Communiqué", "Dire Straits") == []


def test_an_unreachable_service_is_said_plainly(michael: TestClient) -> None:
    web = FakeWeb([], {})
    web.down = True
    use(michael, web)

    response = michael.post(
        "/api/covers/search", json={"artist": "Dire Straits", "album": "Alchemy"}
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Can't reach MusicBrainz right now. Try again later, or choose a picture."
    )
    # Asked again a few times first: MusicBrainz is often busy for a moment.
    assert len(web.asked) == 4


def test_a_search_needs_an_album_and_a_cover_must_be_one_found(
    michael: TestClient,
) -> None:
    use(michael, FakeWeb([], {}))

    blank = michael.post("/api/covers/search", json={"artist": "X", "album": "  "})
    assert blank.status_code == 422
    assert michael.get("/api/covers/nonsense").status_code == 404


def test_searching_needs_a_login(client: TestClient) -> None:
    response = client.post("/api/covers/search", json={"album": "Alchemy"})
    assert response.status_code == 401


def test_requests_name_the_app_and_its_contact() -> None:
    assert user_agent(None).startswith("Songelier/")
    assert user_agent("someone@example.org").endswith(" ( someone@example.org )")
