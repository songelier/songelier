"""Helpers for tests of Migrations: what the Admin's page sends."""

import hashlib
import plistlib
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from conftest import files_under, library
from fastapi.testclient import TestClient
from httpx2 import Response

from songelier.storage.audio_files import read_metadata

# Puts a song in the folder, tagged by its path: the `add` fixture.
AddSong = Callable[..., Path]


def member_id(admin: TestClient, username: str) -> int:
    listed = admin.get("/api/members").json()["members"]
    return next(m["id"] for m in listed if m["username"] == username)


def start(admin: TestClient, **options: object) -> str:
    """Start a Migration; its address."""
    response = admin.post("/api/migrations", json={"folder": "Music", **options})
    assert response.status_code == 201, response.text
    return f"/api/migrations/{response.json()['id']}"


def song(path: str, **changes: object) -> dict:
    """A song as the page sends it, from "Artist/Album/01 Title.mp3"."""
    artist, album, name = path.split("/")[-3:]
    number, _, title = name.rpartition(".")[0].partition(" ")
    tags = {
        "title": title,
        "artist": artist,
        "album": album,
        "track_number": int(number),
        "year": 1985,
        "has_artwork": True,
        "seconds": 200,
        "codec": "mp3",
    }
    file = {
        key: changes.pop(key)
        for key in ("size", "modified", "has_video")
        if key in changes
    }
    return {
        "path": f"Music/{path}",
        "size": 5_000_000,
        "modified": 1,
        "tags": tags | changes,
        **file,
    }


def send(admin: TestClient, at: str, *files: dict, gone: tuple[str, ...] = ()) -> None:
    response = admin.post(f"{at}/files", json={"files": files, "gone": gone})
    assert response.status_code == 204, response.text


def send_library(
    admin: TestClient, at: str, songs: list[dict], playlists: list[dict] | None = None
) -> None:
    response = admin.post(
        f"{at}/library",
        data={"path": "Music/iTunes Library.xml", "modified": "7"},
        files={"file": ("iTunes Library.xml", library_xml(songs, playlists))},
    )
    assert response.status_code == 204, response.text


def library_xml(songs: list[dict], playlists: list[dict] | None = None) -> bytes:
    return plistlib.dumps(
        {
            "Tracks": {
                str(n): {"Track ID": n, "Track Type": "File"} | s
                for n, s in enumerate(songs, start=1)
            },
            "Playlists": playlists or [],
        }
    )


def entry(path: str, **changes: object) -> dict:
    """A song in a library file, from "Artist/Album/01 Title.mp3"."""
    artist, album, name = path.split("/")[-3:]
    number, _, title = name.rpartition(".")[0].partition(" ")
    return {
        "Name": title,
        "Artist": artist,
        "Album": album,
        "Track Number": int(number),
        "Year": 1985,
        "Location": f"file:///Volumes/Old%20disk/Music/{path.replace(' ', '%20')}",
    } | {name.replace("_", " "): value for name, value in changes.items()}


def plan_of(admin: TestClient, at: str) -> dict:
    response = admin.get(f"{at}/plan")
    assert response.status_code == 200, response.text
    return response.json()


def reasons(plan: dict) -> dict[str, list[str]]:
    return {a["title"]: a["reasons"] for a in plan["albums"]}


def left(plan: dict) -> dict[str, list[str]]:
    return {e["reason"]: e["names"] for e in plan["left_behind"]}


# With real files


def scan(
    admin: TestClient,
    music: Path,
    songs: list[dict] | None = None,
    playlists: list[dict] | None = None,
    **options: object,
) -> str:
    """Start a Migration and scan the folder, as the page does. `songs` and
    `playlists` are what a library file in it has."""
    at = start(admin, **options)
    found = []
    for name in files_under(music):
        file = music / name
        metadata = None if file.suffix == ".jpg" else read_metadata(file)
        found.append(
            {
                "path": f"Music/{name}",
                "size": file.stat().st_size,
                "modified": 1,
                "tags": metadata and asdict(metadata),
            }
        )
    send(admin, at, *found)
    if songs:
        send_library(admin, at, songs, playlists)
    assert admin.post(f"{at}/scanned", json={"other_files": 2}).status_code == 204
    return at


def begin(admin: TestClient, at: str) -> dict:
    response = admin.post(f"{at}/upload")
    assert response.status_code == 200, response.text
    return response.json()


def to_send(admin: TestClient, at: str) -> list[dict]:
    response = admin.get(f"{at}/songs")
    assert response.status_code == 200, response.text
    return response.json()["songs"]


def send_song(
    admin: TestClient, at: str, music: Path, song: dict, data: bytes | None = None
) -> Response:
    """Send a song, or other data in its place, with its checksum."""
    original = (music.parent / song["path"]).read_bytes()
    files = {"file": ("song", original if data is None else data)}
    if song["cover"]:
        files["cover"] = ("cover", (music.parent / song["cover"]).read_bytes())
    checksum = hashlib.sha256(original).hexdigest()
    return admin.post(
        f"{at}/songs/{song['id']}", data={"sha256": checksum}, files=files
    )


def send_all(admin: TestClient, at: str, music: Path) -> None:
    for song in to_send(admin, at):
        response = send_song(admin, at, music, song)
        assert response.status_code == 200, response.text
        assert response.json() == {"problem": None}


def current(admin: TestClient) -> dict | None:
    return admin.get("/api/migrations/current").json()["migration"]


def report(admin: TestClient, at: str) -> dict:
    response = admin.get(f"{at}/report")
    assert response.status_code == 200, response.text
    return response.json()


def titles(songs: dict) -> list[str]:
    return sorted(t["title"] for t in songs["tracks"])


# With a library file

MOON = "The Owls/Night/01 Moon.mp3"
STARS = "The Owls/Night/01 Stars.mp3"
SUNRISE = "The Larks/Dawn/01 Sunrise.mp3"
BOUGHT = datetime(2009, 3, 1, 12, 30)
HEARD = datetime(2024, 5, 6, 7, 8, 9)
KNOWN = {
    "Persistent_ID": "A1",
    "Play_Count": 12,
    "Play_Date_UTC": HEARD,
    "Date_Added": BOUGHT,
    "Rating": 80,
    "Loved": True,
}
ARRIVED = {
    "plays": 12,
    "last_played": HEARD.isoformat(),
    "added_at": BOUGHT.isoformat(),
    "rating": 4,
    "mark": "loved",
}


def move_in(
    admin: TestClient,
    music: Path,
    songs: list[dict] | None = None,
    playlists: list[dict] | None = None,
    **options: object,
) -> str:
    """A whole Migration; its address."""
    at = scan(admin, music, songs, playlists, **options)
    begin(admin, at)
    send_all(admin, at, music)
    assert current(admin) is None
    return at


def own_data(client: TestClient) -> dict[str, dict]:
    """The Member's own data for their songs, by title."""
    return {t["title"]: {n: t[n] for n in ARRIVED} for t in library(client)["tracks"]}
