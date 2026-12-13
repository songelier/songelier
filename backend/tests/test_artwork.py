"""The HTTP API seam: a Track's embedded artwork, for the player and lock screen."""

import io
from typing import Any

import pytest
from conftest import (
    PNG,
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    embed_artwork,
    inbox,
    library,
    upload,
)
from fastapi.testclient import TestClient
from PIL import ExifTags, Image, ImageCms
from sqlalchemy import update
from sqlalchemy.orm import Session
from subsonic_schema import failure, make_key

from songelier.storage.models import Track

HTML = b"<!doctype html><script>alert(1)</script>"


@pytest.mark.parametrize("fmt", ["mp3", "flac", "aac"])
def test_embedded_artwork_is_served(
    fmt: str, michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, embed_artwork(make_audio(fmt, **WALK_OF_LIFE)))
    add_all(michael)
    (track,) = library(michael)["tracks"]

    response = michael.get(f"/api/tracks/{track['id']}/artwork")

    assert track["has_artwork"] is True
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content == PNG


def test_a_track_without_artwork_says_so(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    (track,) = library(michael)["tracks"]

    response = michael.get(f"/api/tracks/{track['id']}/artwork")

    assert track["has_artwork"] is False
    assert response.status_code == 404
    assert response.json() == {"detail": "No artwork."}


@pytest.mark.parametrize("fmt", ["mp3", "flac", "aac"])
def test_artwork_that_is_not_a_picture_is_never_served(
    fmt: str, michael: TestClient, make_audio: AudioFactory
) -> None:
    """Served as the HTML it claims to be, its script could act as whoever
    opens it."""
    upload(michael, embed_artwork(make_audio(fmt, **WALK_OF_LIFE), HTML, "text/html"))
    (album,) = inbox(michael)["albums"]
    waiting = michael.get(f"/api/tracks/{album['tracks'][0]['id']}/artwork")
    add_all(michael)
    (track,) = library(michael)["tracks"]
    # As for a song Imported before such artwork was turned away.
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(update(Track).values(has_artwork=True))
        db.commit()

    response = michael.get(f"/api/tracks/{track['id']}/artwork")
    phone = failure(
        michael, "getCoverArt", apiKey=make_key(michael), id=f"tr-{track['id']}"
    )

    assert "No artwork" in album["warnings"]
    assert waiting.status_code == response.status_code == 404
    assert track["has_artwork"] is False
    assert phone["code"] == 70


def test_a_picture_is_served_as_what_it_is_not_what_its_tag_says(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, embed_artwork(make_audio("mp3", **WALK_OF_LIFE), PNG, "text/html"))
    add_all(michael)
    (track,) = library(michael)["tracks"]

    response = michael.get(f"/api/tracks/{track['id']}/artwork")

    assert response.headers["content-type"] == "image/png"
    assert response.content == PNG


def test_a_cover_next_to_the_song_replaces_artwork_that_is_not_a_picture(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    song = embed_artwork(make_audio("mp3", **WALK_OF_LIFE), HTML, "text/html")

    michael.post(
        "/api/inbox",
        files=[
            ("files", ("01.mp3", song.read_bytes())),
            ("files", ("cover.jpg", HTML)),  # not a picture either
            ("files", ("back.png", PNG)),
        ],
    )

    (album,) = inbox(michael)["albums"]
    cover = michael.get(f"/api/tracks/{album['tracks'][0]['id']}/artwork")
    assert "No artwork" not in album["warnings"]
    assert (cover.headers["content-type"], cover.content) == ("image/png", PNG)


def picture(format: str, mode: str = "RGB", **options: Any) -> bytes:
    """A cover of 900 x 600 pixels."""
    out = io.BytesIO()
    Image.new(mode, (900, 600)).save(out, format, **options)
    return out.getvalue()


def shrunk(
    client: TestClient, make_audio: AudioFactory, cover: bytes, size: int
) -> tuple[bytes, Image.Image]:
    """A song with the cover, asked for at a size: the bytes and the picture."""
    upload(client, embed_artwork(make_audio("mp3", **WALK_OF_LIFE), cover))
    add_all(client)
    (track,) = library(client)["tracks"]
    response = client.get(f"/api/tracks/{track['id']}/artwork", params={"size": size})
    assert response.status_code == 200, response.text
    image = Image.open(io.BytesIO(response.content))
    assert response.headers["content-type"] == Image.MIME[image.format or ""]
    return response.content, image


@pytest.mark.parametrize(
    ("cover", "format"),
    [
        (picture("JPEG"), "JPEG"),
        (picture("JPEG", "CMYK"), "JPEG"),
        (picture("PNG"), "JPEG"),  # many times smaller
        (picture("PNG", "P"), "JPEG"),
        (picture("PNG", "RGBA"), "PNG"),  # JPEG can't be see-through
        (picture("PNG", "P", transparency=0), "PNG"),
    ],
)
def test_artwork_is_shrunk_to_the_size_asked_for(
    cover: bytes, format: str, michael: TestClient, make_audio: AudioFactory
) -> None:
    _, image = shrunk(michael, make_audio, cover, 150)

    assert (image.size, image.format) == ((150, 100), format)


def test_artwork_is_never_enlarged(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    cover = picture("PNG")

    assert shrunk(michael, make_audio, cover, 900)[0] == cover


def test_shrunk_artwork_keeps_its_colour_profile(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()

    _, image = shrunk(michael, make_audio, picture("JPEG", icc_profile=profile), 150)

    assert image.info["icc_profile"] == profile


def test_a_photo_that_a_phone_kept_sideways_is_shrunk_upright(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    photo = Image.new("RGB", (900, 600))
    photo.paste("white", (0, 0, 450, 600))  # the left half, which is the top
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6  # to be turned a quarter to the right
    out = io.BytesIO()
    photo.save(out, "JPEG", exif=exif)

    _, image = shrunk(michael, make_audio, out.getvalue(), 150)

    assert image.size == (100, 150)
    assert ExifTags.Base.Orientation not in image.getexif()  # or it's turned again
    top, bottom = (image.convert("L").getpixel((50, y)) for y in (30, 120))
    assert (top, bottom) == (255, 0)


def test_a_garbled_note_of_how_to_turn_a_photo_is_passed_over(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    cover = picture("PNG", exif=b"Exif\0\0MM\0*\0")  # cut off

    _, image = shrunk(michael, make_audio, cover, 150)

    assert image.size == (150, 100)


def damaged(cover: bytes) -> bytes:
    return cover[: len(cover) // 2] + bytes(40)


@pytest.mark.parametrize(
    "cover",
    [
        damaged(picture("JPEG")),
        damaged(picture("PNG")),
        picture("PNG", "I;16"),  # 16-bit greys, which Pillow doesn't resize
    ],
)
def test_artwork_that_cant_be_shrunk_is_served_as_it_is(
    cover: bytes, michael: TestClient, make_audio: AudioFactory
) -> None:
    assert shrunk(michael, make_audio, cover, 150)[0] == cover


def test_each_size_is_kept_apart_and_checked_back_for(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, embed_artwork(make_audio("mp3", **WALK_OF_LIFE), picture("JPEG")))
    add_all(michael)
    (track,) = library(michael)["tracks"]

    def status(size: int, etag: str = "") -> tuple[int, str]:
        response = michael.get(
            f"/api/tracks/{track['id']}/artwork",
            params={"size": size},
            headers={"If-None-Match": etag},
        )
        return response.status_code, response.headers.get("etag", "")

    _, small = status(150)
    assert status(150, small)[0] == 304
    assert status(300, small)[0] == 200
    assert status(0)[0] == 422
