"""The HTTP API seam: replacing the artwork of songs, in the Inbox and the
Collection. The image is embedded in each file (ADR-0003), as a job."""

from conftest import (
    JPEG,
    PNG,
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    embed_artwork,
    files_under,
    inbox,
    inbox_ids,
    other_device,
    upload,
)
from fastapi.testclient import TestClient

from songelier.settings import Settings
from songelier.storage.audio_files import read_artwork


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
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        miles,
        embed_artwork(make_audio("mp3", **WALK_OF_LIFE)),
        make_audio(
            "flac", **{**WALK_OF_LIFE, "title": "Why Worry", "tracknumber": "5"}
        ),
        make_audio("aac", **{**WALK_OF_LIFE, "title": "Ride", "tracknumber": "4"}),
    )
    add_all(miles)
    ids = collection_ids(miles)

    job = replace(other_device(miles, "maud"), "collection", ids, JPEG)

    assert (job["kind"], job["done"], job["total"]) == ("set_artwork", 3, 3)
    for name in files_under(settings.music_root):
        assert read_artwork(settings.music_root / name) == (JPEG, "image/jpeg")
    tracks = miles.get("/api/collection").json()["tracks"]
    assert all(t["has_artwork"] for t in tracks)
    assert miles.get(f"/api/tracks/{ids[0]}/artwork").content == JPEG
    # Nothing is left behind of the uploaded image.
    assert files_under(settings.inbox_dir) == []


def test_artwork_is_replaced_in_the_inbox_by_its_owner_only(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(miles)
    assert "No artwork" in inbox(miles)["albums"][0]["warnings"]

    maud = other_device(miles, "maud")
    response = maud.post(
        "/api/inbox/artwork",
        data={"track_ids": [str(i) for i in ids]},
        files={"image": ("cover.png", PNG, "image/png")},
    )
    assert response.status_code == 404

    replace(miles, "inbox", ids, PNG)

    assert "No artwork" not in inbox(miles)["albums"][0]["warnings"]
    (name,) = files_under(settings.inbox_dir)
    assert read_artwork(settings.inbox_dir / name) == (PNG, "image/png")


def test_only_jpeg_and_png_images_are_taken(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)

    response = miles.post(
        "/api/collection/artwork",
        data={"track_ids": [str(i) for i in collection_ids(miles)]},
        files={"image": ("cover.gif", b"GIF89a....", "image/gif")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Choose a JPEG or PNG image."


def test_browsers_check_back_so_a_new_cover_shows_at_once(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, embed_artwork(make_audio("mp3", **WALK_OF_LIFE)))
    add_all(miles)
    (track_id,) = collection_ids(miles)
    url = f"/api/tracks/{track_id}/artwork"

    first = miles.get(url)
    assert "no-cache" in first.headers["cache-control"]
    etag = first.headers["etag"]
    assert miles.get(url, headers={"If-None-Match": etag}).status_code == 304

    replace(miles, "collection", [track_id], JPEG)

    again = miles.get(url, headers={"If-None-Match": etag})
    assert (again.status_code, again.content) == (200, JPEG)
