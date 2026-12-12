"""The HTTP API seam: replacing the artwork of songs, in the Inbox and the
Collection. The image is embedded in each file (ADR-0003), as a job."""

from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox,
    inbox_ids,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from test_artwork import PNG, embed_artwork

from songelier.settings import Settings
from songelier.storage import read_artwork

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


def replace(client: TestClient, where: str, ids: list[int], image: bytes) -> dict:
    response = client.post(
        f"/api/{where}/artwork",
        data={"track_ids": [str(i) for i in ids]},
        files={"image": ("cover.jpg", image, "image/jpeg")},
    )
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["status"] == "done", job
    return job


def collection_ids(client: TestClient) -> list[int]:
    return [t["id"] for t in client.get("/api/collection").json()["tracks"]]


def test_an_albums_artwork_is_replaced_in_every_file(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        michael,
        embed_artwork(make_audio("mp3", **WALK_OF_LIFE)),
        make_audio(
            "flac", **{**WALK_OF_LIFE, "title": "Why Worry", "tracknumber": "5"}
        ),
        make_audio("aac", **{**WALK_OF_LIFE, "title": "Ride", "tracknumber": "4"}),
    )
    add_all(michael)
    ids = collection_ids(michael)

    job = replace(other_device(michael, "mette"), "collection", ids, JPEG)

    assert (job["kind"], job["done"], job["total"]) == ("set_artwork", 3, 3)
    for name in files_under(settings.music_root):
        assert read_artwork(settings.music_root / name) == (JPEG, "image/jpeg")
    tracks = michael.get("/api/collection").json()["tracks"]
    assert all(t["has_artwork"] for t in tracks)
    assert michael.get(f"/api/tracks/{ids[0]}/artwork").content == JPEG
    # Nothing is left behind of the uploaded image.
    assert files_under(settings.inbox_dir) == []


def test_artwork_is_replaced_in_the_inbox_by_its_owner_only(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(michael)
    assert "No artwork" in inbox(michael)["albums"][0]["warnings"]

    mette = other_device(michael, "mette")
    response = mette.post(
        "/api/inbox/artwork",
        data={"track_ids": [str(i) for i in ids]},
        files={"image": ("cover.png", PNG, "image/png")},
    )
    assert response.status_code == 404

    replace(michael, "inbox", ids, PNG)

    assert "No artwork" not in inbox(michael)["albums"][0]["warnings"]
    (name,) = files_under(settings.inbox_dir)
    assert read_artwork(settings.inbox_dir / name) == (PNG, "image/png")


def test_only_jpeg_and_png_images_are_taken(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)

    response = michael.post(
        "/api/collection/artwork",
        data={"track_ids": [str(i) for i in collection_ids(michael)]},
        files={"image": ("cover.gif", b"GIF89a....", "image/gif")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Choose a JPEG or PNG image."


def test_browsers_check_back_so_a_new_cover_shows_at_once(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, embed_artwork(make_audio("mp3", **WALK_OF_LIFE)))
    add_all(michael)
    (track_id,) = collection_ids(michael)
    url = f"/api/tracks/{track_id}/artwork"

    first = michael.get(url)
    assert "no-cache" in first.headers["cache-control"]
    etag = first.headers["etag"]
    assert michael.get(url, headers={"If-None-Match": etag}).status_code == 304

    replace(michael, "collection", [track_id], JPEG)

    again = michael.get(url, headers={"If-None-Match": etag})
    assert (again.status_code, again.content) == (200, JPEG)
