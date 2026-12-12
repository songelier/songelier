"""The HTTP API seam: a Track's embedded artwork, for the player and lock screen."""

import base64
from pathlib import Path

import mutagen
import pytest
from conftest import WALK_OF_LIFE, AudioFactory, add_all, library, upload
from fastapi.testclient import TestClient
from mutagen.flac import Picture
from mutagen.id3 import APIC
from mutagen.mp4 import MP4Cover

# A 1x1 PNG.
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYPj/HwADAgH/"
    "eL9GtQAAAABJRU5ErkJggg=="
)


def embed_artwork(path: Path) -> Path:
    audio = mutagen.File(path)
    assert audio is not None
    if path.suffix == ".mp3":
        audio.tags.add(APIC(mime="image/png", type=3, data=PNG))  # type: ignore[union-attr]
    elif path.suffix == ".flac":
        picture = Picture()
        picture.mime, picture.type, picture.data = "image/png", 3, PNG
        audio.add_picture(picture)  # type: ignore[attr-defined]
    else:
        audio["covr"] = [MP4Cover(PNG, imageformat=MP4Cover.FORMAT_PNG)]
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
