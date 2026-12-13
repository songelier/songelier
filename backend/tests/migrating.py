"""Helpers for tests of Migrations: what the Admin's page sends."""

import plistlib

from fastapi.testclient import TestClient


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
