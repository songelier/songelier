"""The HTTP API seam: a Track's embedded artwork, for the player and lock screen."""

import base64
from pathlib import Path

import mutagen
import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    inbox,
    library,
    upload,
)
from fastapi.testclient import TestClient
from mutagen.flac import Picture
from mutagen.id3 import APIC
from mutagen.mp4 import MP4Cover
from sqlalchemy import update
from sqlalchemy.orm import Session
from subsonic_schema import failure, make_key

from songelier.models import Track

# A 1x1 PNG.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/"
    "eL9GtQAAAABJRU5ErkJggg=="
)


HTML = b"<!doctype html><script>alert(1)</script>"


def embed_artwork(path: Path, data: bytes = PNG, mime: str = "image/png") -> Path:
    audio = mutagen.File(path)
    assert audio is not None
    if path.suffix == ".mp3":
        audio.tags.add(APIC(mime=mime, type=3, data=data))  # type: ignore[union-attr]
    elif path.suffix == ".flac":
        picture = Picture()
        picture.mime, picture.type, picture.data = mime, 3, data
        audio.add_picture(picture)  # type: ignore[attr-defined]
    else:
        audio["covr"] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_PNG)]
    audio.save()
    return path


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
