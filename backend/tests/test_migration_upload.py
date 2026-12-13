"""Migration: sending the music, stopping, and the report."""

import errno
import hashlib
import shutil
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import mutagen
import pytest
from conftest import (
    AudioFactory,
    add_all,
    add_songs,
    collection,
    files_under,
    inbox,
    inbox_ids,
    library,
    log_in,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from httpx2 import Response
from migrating import entry, left, member_id, plan_of, send, send_library, start
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier import migration_upload, storage
from songelier.listening_history import SongHistory, add_with_history, history_of
from songelier.models import Job, MigrationSong, Track, WaitingHistory
from songelier.settings import Settings
from songelier.storage import Storage, embed_artwork, read_artwork, read_metadata

JPEG = b"\xff\xd8\xff" + b"cover" * 10
OTHER_JPEG = b"\xff\xd8\xff" + b"other" * 50

AddSong = Callable[..., Path]


@pytest.fixture
def music(tmp_path: Path) -> Path:
    """The folder on the Admin's computer."""
    folder = tmp_path / "computer" / "Music"
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def add(make_audio: AudioFactory, music: Path) -> AddSong:
    """Put a song in the folder, tagged by its path: "Artist/Album/01 Title.mp3"."""

    def add(path: str, **tags: str) -> Path:
        artist, album, name = path.split("/")
        number, _, title = name.rpartition(".")[0].partition(" ")
        made = make_audio(
            "mp3",
            0.1,
            **{
                "title": title,
                "artist": artist,
                "album": album,
                "tracknumber": number,
                "date": "1985",
            }
            | tags,
        )
        target = music / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(made, target)
        return target

    return add


def scan(
    admin: TestClient,
    music: Path,
    library: list[dict] | None = None,
    **options: object,
) -> str:
    """Start a Migration and scan the folder, as the page does. `library` has
    the songs of a library file in it."""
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
    if library:
        send_library(admin, at, library)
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


# Sending


def test_albums_appear_whole_in_the_collection_and_the_members_library(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    add("The Larks/Dawn/01 Sunrise.mp3")
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/02 Stars.mp3")
    at = scan(admin, music, member_id=member_id(admin, "mette"))

    began = begin(admin, at)

    assert began["status"] == "upload"
    assert (began["sending"]["albums"], began["sending"]["songs"]) == (2, 3)
    assert len(files_under(settings.backup_dir)) == 1
    sunrise, moon, stars = to_send(admin, at)
    assert moon["path"] == "Music/The Owls/Night/01 Moon.mp3"

    send_song(admin, at, music, sunrise)
    send_song(admin, at, music, moon)

    # Only the Album that is all here.
    assert titles(collection(admin)) == ["Sunrise"]
    assert files_under(settings.music_root) == ["The Larks/Dawn/01 Sunrise.mp3"]
    now = current(admin)
    assert now is not None
    sending = now["sending"]
    assert (sending["albums_done"], sending["songs_done"]) == (1, 2)
    assert 0 < sending["size_done"] < sending["size"]
    assert [s["id"] for s in to_send(admin, at)] == [stars["id"]]

    send_song(admin, at, music, stars)

    assert titles(collection(admin)) == ["Moon", "Stars", "Sunrise"]
    assert files_under(settings.music_root) == [
        "The Larks/Dawn/01 Sunrise.mp3",
        "The Owls/Night/01 Moon.mp3",
        "The Owls/Night/02 Stars.mp3",
    ]
    assert titles(library(other_device(admin, "mette"))) == ["Moon", "Stars", "Sunrise"]
    assert library(admin)["tracks"] == []
    with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
        tracks = db.scalars(select(Track)).all()
        assert {t.imported_by and t.imported_by.username for t in tracks} == {"michael"}
        assert {t.source_name for t in tracks} >= {"01 Moon.mp3"}
    # It is over: nothing waits, and another can start.
    assert current(admin) is None
    assert files_under(settings.inbox_dir) == []
    start(admin)


def test_without_a_member_the_music_only_joins_the_collection(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music)
    begin(admin, at)
    send_all(admin, at, music)

    assert titles(collection(admin)) == ["Moon"]
    assert library(admin)["tracks"] == []


def test_a_member_removed_meanwhile_is_nobody(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    mette = member_id(admin, "mette")
    at = scan(admin, music, member_id=mette)
    begin(admin, at)
    assert admin.delete(f"/api/members/{mette}").status_code == 204

    send_all(admin, at, music)

    assert titles(collection(admin)) == ["Moon"]
    assert report(admin, at)["outcome"]["member"] is None


def test_the_copy_gets_the_tags_of_the_plan_and_the_folders_picture(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    first = add("The Owls/Night/01 Moon.mp3", title="Moon  Song", date="")
    add("The Owls/Night/02 Stars.mp3", artist="The  Owls")
    embed_artwork(first, OTHER_JPEG, "image/jpeg")
    # The one named like a cover wins over the larger one.
    (music / "The Owls/Night/Cover.jpg").write_bytes(JPEG)
    (music / "The Owls/Night/back.jpg").write_bytes(OTHER_JPEG)
    before = {name: (music / name).read_bytes() for name in files_under(music)}
    at = scan(admin, music)
    begin(admin, at)

    assert [s["cover"] for s in to_send(admin, at)] == [
        None,
        "Music/The Owls/Night/Cover.jpg",
    ]
    send_all(admin, at, music)

    moon = settings.music_root / "The Owls/Night/01 Moon Song.mp3"
    stars = settings.music_root / "The Owls/Night/02 Stars.mp3"
    assert mutagen.File(moon, easy=True)["title"] == ["Moon Song"]  # type: ignore[index]
    assert (read := read_metadata(moon)) and read.year == 1985
    assert (read := read_metadata(stars)) and read.artist == "The Owls"
    assert read_artwork(moon) == (OTHER_JPEG, "image/jpeg")
    assert read_artwork(stars) == (JPEG, "image/jpeg")
    assert all(t["has_artwork"] for t in collection(admin)["tracks"])
    assert {name: (music / name).read_bytes() for name in before} == before


def test_a_song_damaged_on_the_way_is_sent_again(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    file = add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music)
    begin(admin, at)
    (song,) = to_send(admin, at)

    damaged = send_song(admin, at, music, song, file.read_bytes()[:-1])

    assert damaged.status_code == 409
    assert damaged.json()["detail"] == "The song was damaged on the way."
    assert to_send(admin, at) == [song]
    assert files_under(settings.inbox_dir) == []

    send_all(admin, at, music)
    assert titles(collection(admin)) == ["Moon"]


def test_sending_a_song_twice_changes_nothing(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/02 Stars.mp3")
    at = scan(admin, music)
    begin(admin, at)
    moon, stars = to_send(admin, at)

    assert send_song(admin, at, music, moon).status_code == 200
    assert send_song(admin, at, music, moon).status_code == 200
    assert len(files_under(settings.inbox_dir)) == 1

    send_song(admin, at, music, stars)
    assert titles(collection(admin)) == ["Moon", "Stars"]
    # The Migration has ended, and knows the song no more.
    assert send_song(admin, at, music, moon).status_code == 404


def test_an_album_comes_in_without_a_song_that_cannot(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    for name in ("01 Moon", "02 Stars", "03 Clouds", "04 Wind"):
        add(f"The Owls/Night/{name}.mp3")
    at = scan(admin, music)
    begin(admin, at)
    moon, stars, clouds, wind = to_send(admin, at)

    (music / "The Owls/Night/01 Moon.mp3").write_bytes(b"not a song any more")
    answer = send_song(admin, at, music, moon)
    assert answer.json() == {
        "problem": "Songelier can't read it. It may be damaged.",
    }
    for song, reason in ((stars, "gone"), (clouds, "unreadable")):
        response = admin.post(f"{at}/songs/{song['id']}/skip", json={"reason": reason})
        assert response.status_code == 200
    now = current(admin)
    assert now and now["sending"]["problems"] == 3
    send_song(admin, at, music, wind)

    assert titles(collection(admin)) == ["Wind"]
    assert report(admin, at)["outcome"]["problems"] == [
        {
            "song": "Music/The Owls/Night/01 Moon.mp3",
            "reason": "Songelier can't read it. It may be damaged.",
        },
        {
            "song": "Music/The Owls/Night/02 Stars.mp3",
            "reason": "It is no longer in the folder.",
        },
        {
            "song": "Music/The Owls/Night/03 Clouds.mp3",
            "reason": "The computer couldn't read it.",
        },
    ]


def test_albums_that_are_there_already_are_not_sent(
    admin: TestClient, music: Path, add: AddSong, make_audio: AudioFactory
) -> None:
    add_songs(
        admin,
        make_audio(
            "mp3", title="Sunrise", artist="The Larks", album="Dawn", tracknumber="1"
        ),
    )
    add("The Larks/Dawn/01 Sunrise.mp3")
    add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music)

    assert left(plan_of(admin, at)) == {
        "Albums that are in the Collection already": [
            "Music/The Larks/Dawn/01 Sunrise.mp3"
        ]
    }
    begin(admin, at)
    assert [s["path"] for s in to_send(admin, at)] == [
        "Music/The Owls/Night/01 Moon.mp3"
    ]


# Held back


def held_back(admin: TestClient, music: Path, add: AddSong, **options: Any) -> str:
    """A finished Migration of one Album straight in and one held back, as two
    of its songs have the same number."""
    add("The Larks/Dawn/01 Sunrise.mp3")
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/01 Stars.mp3")
    at = scan(admin, music, **options)
    begin(admin, at)
    # What is held back comes last.
    assert [Path(s["path"]).stem for s in to_send(admin, at)][0] == "01 Sunrise"
    send_all(admin, at, music)
    assert current(admin) is None
    return at


def test_a_held_back_album_waits_in_the_admins_inbox(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    at = held_back(admin, music, add, member_id=member_id(admin, "mette"))

    assert titles(collection(admin)) == ["Sunrise"]
    (album,) = inbox(admin)["albums"]
    assert (album["album"], album["held_back"], album["for_member"]) == (
        "Night",
        True,
        "mette",
    )
    assert "Track 1 is several songs: Moon, Stars" in album["warnings"]
    assert [t["source_name"] for t in album["tracks"]] == [
        "01 Moon.mp3",
        "01 Stars.mp3",
    ]
    assert len(files_under(settings.inbox_dir)) == 2
    for name in ("anna", "mette"):
        assert inbox(other_device(admin, name))["albums"] == []

    made = report(admin, at)
    night = {"title": "Night", "artist": "The Owls", "songs": 2}
    assert [a["title"] for a in made["outcome"]["albums"]] == ["Dawn"]
    assert made["outcome"]["held_back"] == made["waiting"] == [night]


def test_once_put_right_it_goes_into_the_library_it_is_for(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    at = held_back(admin, music, add, member_id=member_id(admin, "mette"))
    (moon, stars) = inbox_ids(admin)
    edited = admin.post(
        "/api/inbox/edit", json={"track_ids": [stars], "changes": {"track_number": 2}}
    )
    assert edited.status_code == 202
    cover = admin.post(
        "/api/inbox/artwork",
        data={"track_ids": [moon, stars]},
        files={"image": ("cover.jpg", JPEG)},
    )
    assert cover.status_code == 202
    (album,) = inbox(admin)["albums"]
    assert album["warnings"] == []
    assert album["for_member"] == "mette"

    add_all(admin)

    assert files_under(settings.music_root) == [
        "The Larks/Dawn/01 Sunrise.mp3",
        "The Owls/Night/01 Moon.mp3",
        "The Owls/Night/02 Stars.mp3",
    ]
    mette = other_device(admin, "mette")
    assert titles(library(mette)) == ["Moon", "Stars", "Sunrise"]
    assert library(admin)["tracks"] == []
    made = report(admin, at)
    assert (made["waiting"], len(made["outcome"]["held_back"])) == ([], 1)


@pytest.mark.parametrize("chosen", [False, True])
def test_a_held_back_album_for_nobody_goes_into_nobodys_library(
    admin: TestClient, music: Path, add: AddSong, chosen: bool
) -> None:
    """Nobody was chosen, or they have been removed since."""
    mette = member_id(admin, "mette")
    held_back(admin, music, add, member_id=mette if chosen else None)
    admin.delete(f"/api/members/{mette}")
    (album,) = inbox(admin)["albums"]
    assert (album["held_back"], album["for_member"]) == (True, None)

    add_all(admin)

    assert titles(collection(admin)) == ["Moon", "Stars", "Sunrise"]
    assert library(admin)["tracks"] == []


def test_a_held_back_album_can_be_discarded(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    at = held_back(admin, music, add)

    response = admin.post("/api/inbox/discard", json={"track_ids": inbox_ids(admin)})

    assert response.json() == {"discarded": 2}
    assert files_under(settings.inbox_dir) == []
    assert report(admin, at)["waiting"] == []


def test_it_is_not_mixed_with_the_same_album_imported(
    admin: TestClient, music: Path, add: AddSong, make_audio: AudioFactory
) -> None:
    held_back(admin, music, add, member_id=member_id(admin, "mette"))
    upload(
        admin,
        make_audio(
            "mp3", title="Wind", artist="The Owls", album="Night", tracknumber="3"
        ),
    )

    albums = inbox(admin)["albums"]
    assert sorted((a["held_back"], len(a["tracks"])) for a in albums) == [
        (False, 1),
        (True, 2),
    ]
    add_all(admin)
    assert titles(library(admin)) == ["Wind"]


# Listening history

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
    admin: TestClient, music: Path, library: list[dict], **options: object
) -> None:
    """A whole Migration with a library file."""
    at = scan(admin, music, library, **options)
    begin(admin, at)
    send_all(admin, at, music)
    assert current(admin) is None


def own_data(client: TestClient) -> dict[str, dict]:
    """The Member's own data for their songs, by title."""
    return {t["title"]: {n: t[n] for n in ARRIVED} for t in library(client)["tracks"]}


def test_the_listening_history_comes_along(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add(SUNRISE)
    mette = member_id(admin, "mette")
    move_in(admin, music, [entry(SUNRISE, **KNOWN)], member_id=mette)

    assert own_data(other_device(admin, "mette")) == {"Sunrise": ARRIVED}
    # When they got it is also when it came into the Collection.
    (track,) = collection(admin)["tracks"]
    assert track["imported_at"] == ARRIVED["added_at"]


def test_without_a_member_only_the_dates_come_along(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add(SUNRISE)
    move_in(admin, music, [entry(SUNRISE, **KNOWN)])

    (track,) = collection(admin)["tracks"]
    assert track["imported_at"] == ARRIVED["added_at"]
    assert library(admin)["tracks"] == []


def test_a_held_back_album_keeps_its_history_while_it_waits(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add(MOON)
    add(STARS)
    known = [entry(MOON, **KNOWN), entry(STARS, Date_Added=BOUGHT)]
    move_in(admin, music, known, member_id=member_id(admin, "mette"))
    mette = other_device(admin, "mette")
    assert own_data(mette) == {}
    changes = {"track_number": 2, "title": "Many Stars"}
    admin.post(
        "/api/inbox/edit", json={"track_ids": inbox_ids(admin)[1:], "changes": changes}
    )

    add_all(admin)

    data = own_data(mette)
    assert data["Moon"] == ARRIVED
    assert data["Many Stars"]["added_at"] == ARRIVED["added_at"]
    assert data["Many Stars"]["plays"] == 0
    added = {t["imported_at"] for t in collection(admin)["tracks"]}
    assert added == {ARRIVED["added_at"]}
    with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.scalars(select(WaitingHistory)).all() == []


def test_the_best_file_gets_the_plays_of_the_others(
    admin: TestClient,
    music: Path,
    add: AddSong,
    make_audio: AudioFactory,
) -> None:
    add(SUNRISE)
    better = make_audio(
        "flac", 0.1, title="Sunrise", artist="The Larks", album="Dawn", tracknumber="1"
    )
    shutil.move(better, music / "The Larks/Dawn/01 Sunrise.flac")
    known = [
        entry(SUNRISE, **KNOWN),
        entry("The Larks/Dawn/01 Sunrise.flac", Persistent_ID="B2", Play_Count=3),
    ]
    move_in(admin, music, known, member_id=member_id(admin, "michael"))

    assert own_data(admin) == {"Sunrise": ARRIVED | {"plays": 15}}


@pytest.mark.parametrize("keep", [True, False])
def test_the_same_library_again_adds_no_plays_twice(
    admin: TestClient, music: Path, add: AddSong, keep: bool
) -> None:
    """After one that was stopped, and what had arrived kept or removed."""
    add(SUNRISE)
    add(MOON)
    known = [entry(SUNRISE, **KNOWN), entry(MOON, **KNOWN | {"Persistent_ID": "B2"})]
    michael = member_id(admin, "michael")
    at = scan(admin, music, known, member_id=michael)
    begin(admin, at)
    send_song(admin, at, music, to_send(admin, at)[0])
    assert own_data(admin) == {"Sunrise": ARRIVED}
    admin.post(f"{at}/stop", json={"keep": keep})
    assert own_data(admin) == ({"Sunrise": ARRIVED} if keep else {})

    move_in(admin, music, known, member_id=michael)

    assert own_data(admin) == {"Sunrise": ARRIVED, "Moon": ARRIVED}


def test_it_is_joined_with_what_the_member_has_already(
    admin: TestClient, make_audio: AudioFactory
) -> None:
    ids = add_songs(admin, make_audio("mp3", title="Moon", artist="X", album="Y"))
    at = f"/api/library/{ids['Moon']}"
    played = admin.post(f"{at}/plays").json()["last_played"]
    admin.patch(at, json={"rating": 2, "mark": "disliked"})

    def bring(**changes: object) -> dict:
        known = {k.replace("_", " "): v for k, v in (KNOWN | changes).items()}
        with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
            track = db.get_one(Track, ids["Moon"])
            michael = member_id(admin, "michael")
            add_with_history(db, michael, track, history_of([known]))
            db.commit()
        return own_data(admin)["Moon"]

    mine = {"last_played": played, "rating": 2, "mark": "disliked"}
    assert bring() == ARRIVED | mine | {"plays": 13}
    # Again, and once more when it has been played there since.
    assert bring() == ARRIVED | mine | {"plays": 13}
    assert bring(Play_Count=14)["plays"] == 15
    # From another computer.
    assert bring(Persistent_ID="C3", Play_Count=5)["plays"] == 20


def test_only_what_makes_sense_is_read_of_the_history() -> None:
    made_up = {
        "Rating": 100,
        "Rating Computed": True,
        "Play Count": -1,
        # Computers whose clock was wrong.
        "Play Date UTC": "2100-01-01T00:00:00",
        "Date Added": "1904-01-01T00:00:00",
    }
    assert history_of([made_up]) == SongHistory()
    stars = [history_of([{"Rating": r}]).rating for r in (0, 10, 20, 50, 100)]
    assert stars == [0, 1, 1, 3, 5]
    assert history_of([{"Favorited": True}]).mark == "loved"
    assert history_of([{"Disliked": True}]).mark == "disliked"


# Starting


def test_it_needs_a_finished_scan_with_something_to_send(
    admin: TestClient, music: Path
) -> None:
    at = start(admin)
    response = admin.post(f"{at}/upload")
    assert (response.status_code, response.json()["detail"]) == (
        409,
        "Finish the scan first.",
    )
    admin.delete(at)

    response = admin.post(f"{scan(admin, music)}/upload")
    assert (response.status_code, response.json()["detail"]) == (
        409,
        "There is no music to move in.",
    )


def test_it_does_not_start_without_room_for_everything(
    admin: TestClient,
    settings: Settings,
    music: Path,
    add: AddSong,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music)
    usage = shutil.disk_usage("/")._replace(free=storage.KEEP_FREE + 100)
    monkeypatch.setattr(storage.shutil, "disk_usage", lambda path: usage)

    response = admin.post(f"{at}/upload")

    assert response.status_code == 507
    assert "too little disk space: the music takes 0.0 GB" in response.json()["detail"]
    assert files_under(settings.backup_dir) == []
    now = current(admin)
    assert now and (now["status"], now["sending"]) == ("scan", None)


def test_it_does_not_start_without_a_backup(
    admin: TestClient, music: Path, add: AddSong, monkeypatch: pytest.MonkeyPatch
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music)

    def fail(settings: Settings) -> Path:
        raise OSError(errno.EIO, "The share is gone")

    monkeypatch.setattr(migration_upload, "take_backup", fail)

    response = admin.post(f"{at}/upload")

    assert response.status_code == 409
    assert "couldn't be backed up" in response.json()["detail"]
    now = current(admin)
    assert now and now["status"] == "scan"


def test_once_it_has_begun_the_plan_stays(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Larks/Dawn/01 Sunrise.mp3")
    at = scan(admin, music)
    plan = plan_of(admin, at)
    begin(admin, at)
    send_song(admin, at, music, to_send(admin, at)[0])

    for response in (
        admin.patch(at, json={"skip_folders": ["Music/The Owls"]}),
        admin.post(f"{at}/files", json={}),
        admin.post(f"{at}/scanned", json={}),
        admin.delete(at),
        admin.post("/api/migrations", json={"folder": "Other"}),
    ):
        assert response.status_code == 409
    assert plan_of(admin, at) == plan


def test_only_the_admin_who_started_it_sends_the_music(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music)
    anna = other_device(admin, "anna")
    assert anna.post(f"{at}/upload").status_code == 403
    begin(admin, at)
    (song,) = to_send(admin, at)

    assert anna.get(f"{at}/songs").status_code == 403
    assert send_song(anna, at, music, song).status_code == 403
    mette = other_device(admin, "mette")
    assert mette.post(f"{at}/stop", json={"keep": False}).status_code == 403
    # But every Admin sees how far it is.
    now = current(anna)
    assert now and (now["mine"], now["sending"]["songs"]) == (False, 1)


# Going on after trouble


def test_a_restart_finishes_putting_an_album_in_place(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/02 Stars.mp3")
    at = scan(admin, music)
    begin(admin, at)
    worker = admin.app.state.worker  # type: ignore[attr-defined]
    worker.paused = True
    send_all(admin, at, music)
    # The app stopped when it had moved the first song.
    with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
        first = db.scalars(select(MigrationSong)).first()
        assert first and first.inbox_path
        first.target = target = "The Owls/Night/01 Moon.mp3"
        Storage(settings).move_to_music_folder(first.inbox_path, target)
        db.scalars(select(Job).where(Job.status == "queued")).one().status = "running"
        db.commit()
    assert collection(admin)["tracks"] == []

    worker.paused = False
    worker.start()

    assert titles(collection(admin)) == ["Moon", "Stars"]
    assert files_under(settings.music_root) == [
        "The Owls/Night/01 Moon.mp3",
        "The Owls/Night/02 Stars.mp3",
    ]
    assert current(admin) is None


@pytest.fixture
def full_disk(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """The music folder's disk is full after one song, until it is emptied."""
    move = Storage.move_to_music_folder
    moved: list[str] = []
    full = [True]

    def failing(self: Storage, source: str, target: str) -> None:
        if full and moved:
            raise OSError(errno.ENOSPC, "No space left on device")
        moved.append(target)
        move(self, source, target)

    monkeypatch.setattr(Storage, "move_to_music_folder", failing)
    return full


def test_an_album_that_could_not_be_put_in_place_is_tried_again(
    admin: TestClient,
    settings: Settings,
    music: Path,
    add: AddSong,
    full_disk: list[bool],
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/02 Stars.mp3")
    at = scan(admin, music)
    begin(admin, at)
    send_all(admin, at, music)

    assert collection(admin)["tracks"] == []
    now = current(admin)
    assert now and now["sending"]["error"] == "No space left on device"
    assert now["sending"]["songs_done"] == 2

    full_disk.clear()
    # Another song has taken the name meanwhile.
    taken = settings.music_root / "The Owls/Night/02 Stars.mp3"
    taken.write_bytes(b"another")
    begin(admin, at)

    assert titles(collection(admin)) == ["Moon", "Stars"]
    assert taken.read_bytes() == b"another"
    assert files_under(settings.music_root) == [
        "The Owls/Night/01 Moon.mp3",
        "The Owls/Night/02 Stars 2.mp3",
        "The Owls/Night/02 Stars.mp3",
    ]
    assert current(admin) is None


def test_a_restart_finishes_putting_an_album_in_the_inbox(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/01 Stars.mp3")
    at = scan(admin, music)
    begin(admin, at)
    worker = admin.app.state.worker  # type: ignore[attr-defined]
    worker.paused = True
    send_all(admin, at, music)
    with Session(admin.app.state.engine) as db:  # type: ignore[attr-defined]
        first = db.scalars(select(MigrationSong)).first()
        assert first and first.inbox_path
        admins = member_id(admin, "michael")
        first.target = target = Storage(settings).inbox_path(admins, first.inbox_path)
        Storage(settings).move_within_inbox(first.inbox_path, target)
        db.commit()

    worker.paused = False
    worker.start()

    (album,) = inbox(admin)["albums"]
    assert [t["title"] for t in album["tracks"]] == ["Moon", "Stars"]
    assert len(files_under(settings.inbox_dir)) == 2


# Stopping


def half_sent(admin: TestClient, music: Path, add: AddSong) -> str:
    """A Migration of two Albums, with one whole and half of the other here."""
    add("The Larks/Dawn/01 Sunrise.mp3")
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/02 Stars.mp3")
    at = scan(admin, music)
    begin(admin, at)
    for song in to_send(admin, at)[:2]:
        send_song(admin, at, music, song)
    return at


def test_stopping_can_keep_the_albums_that_arrived(
    admin: TestClient, settings: Settings, music: Path, add: AddSong
) -> None:
    at = half_sent(admin, music, add)

    response = admin.post(f"{at}/stop", json={"keep": True})

    assert response.status_code == 200
    assert titles(collection(admin)) == ["Sunrise"]
    assert files_under(settings.music_root) == ["The Larks/Dawn/01 Sunrise.mp3"]
    assert files_under(settings.inbox_dir) == []
    assert current(admin) is None
    made = report(admin, at)
    assert made["status"] == "stopped"
    assert [a["title"] for a in made["outcome"]["albums"]] == ["Dawn"]
    assert made["outcome"]["not_sent"] == [
        {"title": "Night", "artist": "The Owls", "songs": 2}
    ]
    assert admin.post(f"{at}/stop", json={"keep": True}).status_code == 409


def test_stopping_can_remove_what_arrived_and_nothing_else(
    admin: TestClient,
    settings: Settings,
    music: Path,
    add: AddSong,
    make_audio: AudioFactory,
) -> None:
    add_songs(
        admin,
        make_audio("mp3", title="Dusk", artist="The Larks", album="Evening"),
    )
    at = half_sent(admin, music, add)
    assert titles(collection(admin)) == ["Dusk", "Sunrise"]

    # Any Admin can, as the one who started it may be away.
    anna = other_device(admin, "anna")
    assert anna.post(f"{at}/stop", json={"keep": False}).status_code == 200

    assert titles(collection(admin)) == ["Dusk"]
    assert files_under(settings.music_root) == ["The Larks/Evening/Dusk.mp3"]
    outcome = report(admin, at)["outcome"]
    assert (outcome["removed"], outcome["songs"], outcome["albums"]) == (True, 0, [])


@pytest.mark.parametrize("keep", [True, False])
def test_stopping_keeps_or_removes_what_is_in_the_inbox_too(
    admin: TestClient, settings: Settings, music: Path, add: AddSong, keep: bool
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/01 Stars.mp3")
    add("The Wrens/Rain/01 Drops.mp3")
    add("The Wrens/Rain/01 Puddles.mp3")
    at = scan(admin, music)
    begin(admin, at)
    for song in to_send(admin, at)[:3]:
        send_song(admin, at, music, song)

    admin.post(f"{at}/stop", json={"keep": keep})

    assert len(inbox_ids(admin)) == len(files_under(settings.inbox_dir))
    assert [a["album"] for a in inbox(admin)["albums"]] == (["Night"] if keep else [])
    made = report(admin, at)
    assert len(made["waiting"]) == len(made["outcome"]["held_back"]) == int(keep)


def test_stopping_leaves_no_half_album_in_the_music_folder(
    admin: TestClient,
    settings: Settings,
    music: Path,
    add: AddSong,
    full_disk: list[bool],
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Owls/Night/02 Stars.mp3")
    at = scan(admin, music)
    begin(admin, at)
    send_all(admin, at, music)
    assert files_under(settings.music_root) == ["The Owls/Night/01 Moon.mp3"]

    admin.post(f"{at}/stop", json={"keep": True})

    assert files_under(settings.music_root) == []
    assert current(admin) is None


# The report


def test_every_admin_can_read_the_report_later(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    add("The Larks/Dawn/01 Sunrise.mp3", date="")
    add("The Wrens/Rain/01 Drops.mp3", tracknumber="")
    (music / "The Larks/Dawn/cover.jpg").write_bytes(JPEG)
    at = scan(admin, music, member_id=member_id(admin, "mette"))
    assert admin.get(f"{at}/report").status_code == 404
    begin(admin, at)
    send_all(admin, at, music)
    anna = other_device(admin, "anna")

    (listed,) = anna.get("/api/migrations").json()["migrations"]
    assert (listed["folder"], listed["status"], listed["started_by"]) == (
        "Music",
        "done",
        "michael",
    )
    assert (listed["albums"], listed["songs"]) == (2, 2)

    made = report(anna, at)
    assert made["outcome"]["member"] == "mette"
    assert [a["title"] for a in made["outcome"]["albums"]] == ["Dawn", "Night"]
    assert made["outcome"]["no_cover"] == ["The Owls: Night"]
    assert made["outcome"]["no_year"] == ["The Larks: Dawn"]
    assert made["plan"]["other_files"] == 2

    text = anna.get(f"{at}/report.txt")
    assert text.headers["content-disposition"].startswith("attachment; filename=")
    assert "2 songs in 2 Albums are in the Collection" in text.text
    assert "The Wrens: Rain, 1 song. No track number: Drops" in text.text
    assert "Still waiting in the Inbox of michael (1)" in text.text

    mette = other_device(admin, "mette")
    for address in ("/api/migrations", f"{at}/report", f"{at}/report.txt"):
        assert mette.get(address).status_code == 403


def test_the_report_outlives_the_admin_and_the_member(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add("The Owls/Night/01 Moon.mp3")
    at = scan(admin, music, member_id=member_id(admin, "mette"))
    begin(admin, at)
    send_all(admin, at, music)
    log_in(admin, "anna")
    for name in ("mette", "michael"):
        address = f"/api/members/{member_id(admin, name)}"
        assert admin.delete(address).status_code == 204

    outcome = report(admin, at)["outcome"]
    assert (outcome["started_by"], outcome["member"]) == ("michael", "mette")
