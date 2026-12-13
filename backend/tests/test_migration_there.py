"""Migration: songs and Albums that are in the Collection already."""

import shutil
from dataclasses import replace
from pathlib import Path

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
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from migrating import (
    ARRIVED,
    KNOWN,
    MOON,
    STARS,
    SUNRISE,
    AddSong,
    begin,
    current,
    entry,
    left,
    member_id,
    move_in,
    own_data,
    plan_of,
    report,
    scan,
    send_all,
    send_song,
    titles,
    to_send,
)

from songelier.migration.songs_there import SongsThere, SongThere
from songelier.settings import Settings
from songelier.storage.audio_files import TrackMetadata

NOON = "The Larks/Dawn/02 Noon.mp3"
DUSK = "The Larks/Dawn/03 Dusk.mp3"


@pytest.fixture
def dawn(admin: TestClient, make_audio: AudioFactory) -> None:
    """The Larks' Dawn, Imported by the Admin without its song 2."""
    tags = {"artist": "The Larks", "album": "Dawn"}
    add_songs(
        admin,
        make_audio("mp3", 0.1, title="Sunrise", tracknumber="1", **tags),
        make_audio("mp3", 0.1, title="Dusk", tracknumber="3", **tags),
    )


@pytest.fixture
def folder(music: Path, add: AddSong) -> Path:
    """All of Dawn."""
    for path in (SUNRISE, NOON, DUSK):
        add(path)
    return music


def everything(admin: TestClient, settings: Settings) -> dict:
    """What a Migration could change."""
    members = [admin, *(other_device(admin, name) for name in ("anna", "mette"))]
    return {
        "collection": collection(admin)["tracks"],
        "inbox": inbox(admin),
        "libraries": [library(m)["tracks"] for m in members],
        "playlists": [
            m.get(f"/api/playlists/{p['id']}").json()
            for m in members
            for p in m.get("/api/playlists").json()["playlists"]
        ],
        "files": files_under(settings.music_root) + files_under(settings.inbox_dir),
    }


def test_an_album_that_is_there_is_completed(
    admin: TestClient, dawn: None, folder: Path
) -> None:
    others = own_data(admin)
    songs = [
        entry(SUNRISE, **KNOWN),
        entry(NOON, Persistent_ID="N"),
        entry(DUSK, Persistent_ID="D"),
    ]
    items = [{"Track ID": n} for n in (3, 1, 2)]
    playlists = [{"Name": "Day", "Playlist Items": items}]
    at = scan(admin, folder, songs, playlists, member_id=member_id(admin, "mette"))

    (album,) = plan_of(admin, at)["albums"]
    assert (album["songs"], album["there"], album["reasons"]) == (1, 2, [])
    begin(admin, at)
    assert [s["path"] for s in to_send(admin, at)] == [f"Music/{NOON}"]
    send_all(admin, at, folder)

    assert titles(collection(admin)) == ["Dusk", "Noon", "Sunrise"]
    mette = other_device(admin, "mette")
    assert titles(library(mette)) == ["Dusk", "Noon", "Sunrise"]
    assert own_data(mette)["Sunrise"] == ARRIVED
    (day,) = mette.get("/api/playlists").json()["playlists"]
    made = mette.get(f"/api/playlists/{day['id']}").json()
    assert [e["title"] for e in made["entries"]] == ["Dusk", "Sunrise", "Noon"]
    # What others have stays as it was.
    assert own_data(admin) == others
    outcome = report(admin, at)["outcome"]
    assert (outcome["songs"], outcome["there"], outcome["better"]) == (1, 2, [])
    text = admin.get(f"{at}/report.txt").text
    assert "2 songs were in the Collection already, and were not sent again." in text


def test_nothing_is_sent_when_all_of_it_is_there(
    admin: TestClient, settings: Settings, dawn: None, music: Path, add: AddSong
) -> None:
    add(SUNRISE)
    before = files_under(settings.music_root)
    at = scan(admin, music, member_id=member_id(admin, "mette"))
    plan = plan_of(admin, at)
    assert plan["albums"] == []
    assert [(a["title"], a["there"]) for a in plan["complete_albums"]] == [("Dawn", 1)]

    begin(admin, at)

    assert current(admin) is None
    assert report(admin, at)["status"] == "done"
    assert titles(library(other_device(admin, "mette"))) == ["Sunrise"]
    assert files_under(settings.music_root) == before


def test_without_a_member_only_the_missing_songs_come_in(
    admin: TestClient, dawn: None, folder: Path
) -> None:
    move_in(admin, folder)

    assert titles(collection(admin)) == ["Dusk", "Noon", "Sunrise"]
    assert titles(library(admin)) == ["Dusk", "Sunrise"]


def test_an_album_that_was_unticked_stays_out_of_the_library(
    admin: TestClient, dawn: None, folder: Path
) -> None:
    at = scan(admin, folder, member_id=member_id(admin, "mette"))
    (album,) = plan_of(admin, at)["albums"]
    admin.patch(at, json={"skip_albums": [album["key"]]})

    plan = plan_of(admin, at)
    assert (plan["albums"], plan["complete_albums"]) == ([], [])
    assert admin.post(f"{at}/upload").status_code == 409


def test_the_same_folder_again_changes_nothing(
    admin: TestClient, settings: Settings, folder: Path, add: AddSong
) -> None:
    """Whatever has been done with the songs since."""
    rain = ("The Wrens/Rain/01 Drops.mp3", "The Wrens/Rain/01 Puddles.mp3")
    paths = (SUNRISE, NOON, DUSK, MOON, STARS, *rain)
    for path in (MOON, STARS, *rain):
        add(path)
    songs = [
        entry(path, **KNOWN | {"Persistent_ID": f"S{n}"})
        for n, path in enumerate(paths)
    ]
    items = [{"Track ID": n} for n in range(1, 8)]
    playlists = [{"Name": "All", "Playlist Items": items}]
    mette = member_id(admin, "mette")
    move_in(admin, folder, songs, playlists, member_id=mette)
    # One held-back Album is put right under another name, the other waits.
    night = [t["id"] for a in inbox(admin)["albums"][:1] for t in a["tracks"]]
    for n, track in enumerate(night, start=1):
        changes = {"track_number": n, "album": "Nights", "title": f"Star {n}"}
        body = {"track_ids": [track], "changes": changes}
        admin.post("/api/inbox/edit", json=body)
    admin.post("/api/inbox/add-to-collection", json={"track_ids": night})
    sunrise = next(
        t["id"] for t in collection(admin)["tracks"] if t["title"] == "Sunrise"
    )
    changes = {"title": "Sun-up", "album": "Dawn (Deluxe)"}
    body = {"track_ids": [sunrise], "changes": changes}
    assert admin.post("/api/collection/edit", json=body).status_code == 202
    before = everything(admin, settings)
    assert len(inbox_ids(admin)) == 2

    at = scan(admin, folder, songs, playlists, member_id=mette)
    plan = plan_of(admin, at)
    assert plan["albums"] == []
    waiting = {a["title"]: a["in_inbox"] for a in plan["complete_albums"]}
    assert waiting == {"Dawn": 0, "Night": 0, "Rain": 2}
    begin(admin, at)

    assert current(admin) is None
    assert everything(admin, settings) == before


def test_a_song_that_waits_for_someone_else_is_not_sent_again(
    admin: TestClient, music: Path, add: AddSong
) -> None:
    add(MOON)
    add(STARS)
    add(SUNRISE)
    songs = [entry(path, Persistent_ID=path) for path in (MOON, SUNRISE)]
    items = [{"Track ID": 1}, {"Track ID": 2}]
    playlists = [{"Name": "Night", "Playlist Items": items}]
    mette, anna = (member_id(admin, name) for name in ("mette", "anna"))
    move_in(admin, music, songs, playlists, member_id=mette)

    at = move_in(admin, music, songs, playlists, member_id=anna)

    assert len(inbox_ids(admin)) == 2
    (listed,) = report(admin, at)["playlists"]
    assert (listed["songs"], listed["waiting"]) == (1, [])
    assert listed["left_out"] == ["The Owls: Night: Moon"]
    add_all(admin)
    assert titles(library(other_device(admin, "mette"))) == ["Moon", "Stars", "Sunrise"]
    # Once it is in the Collection, it can come along for the other as well.
    at = move_in(admin, music, songs, playlists, member_id=anna)
    (listed,) = report(admin, at)["playlists"]
    assert (listed["songs"], listed["left_out"]) == (2, [])
    assert titles(library(other_device(admin, "anna"))) == ["Moon", "Stars", "Sunrise"]


def test_a_better_file_is_reported_and_not_used(
    admin: TestClient,
    settings: Settings,
    dawn: None,
    music: Path,
    add: AddSong,
    make_audio: AudioFactory,
) -> None:
    tags = {"artist": "The Larks", "album": "Dawn"}
    flac = make_audio("flac", 0.1, title="Sunrise", tracknumber="1", **tags)
    dusk = add(DUSK)
    shutil.move(flac, music / "The Larks/Dawn/01 Sunrise.flac")
    with dusk.open("ab") as file:
        file.write(b"\0" * 20_000)
    before = files_under(settings.music_root)

    at = move_in(admin, music, member_id=member_id(admin, "mette"))

    assert files_under(settings.music_root) == before
    sunrise, louder = sorted(
        report(admin, at)["outcome"]["better"], key=lambda b: b["path"]
    )
    assert sunrise == {
        "song": "The Larks: Dawn: Sunrise",
        "path": "Music/The Larks/Dawn/01 Sunrise.flac",
        "why": "FLAC instead of MP3",
    }
    assert louder["song"] == "The Larks: Dawn: Dusk"
    assert "kbit/s instead of" in louder["why"]
    assert "The Larks: Dawn: Sunrise: FLAC instead of MP3" in (
        admin.get(f"{at}/report.txt").text
    )


def test_another_song_with_the_same_number_is_held_back(
    admin: TestClient, dawn: None, music: Path, make_audio: AudioFactory
) -> None:
    other = make_audio(
        "mp3", 3, title="Fog", artist="The Larks", album="Dawn", tracknumber="1"
    )
    (music / "The Larks/Dawn").mkdir(parents=True)
    shutil.move(other, music / "The Larks/Dawn/01 Fog.mp3")
    at = scan(admin, music)

    (album,) = plan_of(admin, at)["albums"]
    assert album["reasons"] == ["Track 1 is several songs: Fog, Sunrise"]
    begin(admin, at)
    send_all(admin, at, music)

    (waiting,) = inbox(admin)["albums"]
    assert [t["title"] for t in waiting["tracks"]] == ["Fog"]
    add_all(admin)
    assert titles(collection(admin)) == ["Dusk", "Fog", "Sunrise"]


@pytest.mark.parametrize("keep", [True, False])
def test_stopping_never_removes_what_was_there(
    admin: TestClient, dawn: None, folder: Path, add: AddSong, keep: bool
) -> None:
    add(MOON)
    before = own_data(admin)
    at = scan(admin, folder, member_id=member_id(admin, "mette"))
    begin(admin, at)
    send_song(admin, at, folder, to_send(admin, at)[0])
    mette = other_device(admin, "mette")
    assert titles(library(mette)) == ["Noon"]

    admin.post(f"{at}/stop", json={"keep": keep})

    there = ["Dusk", "Sunrise"]
    noon = ["Noon"] if keep else []
    assert titles(collection(admin)) == sorted(there + noon)
    assert titles(library(mette)) == (sorted(there + noon) if keep else [])
    assert own_data(admin) == before


def test_a_song_deleted_meanwhile_is_no_trouble(
    admin: TestClient, dawn: None, folder: Path
) -> None:
    at = scan(admin, folder, member_id=member_id(admin, "mette"))
    begin(admin, at)
    dusk = next(t["id"] for t in collection(admin)["tracks"] if t["title"] == "Dusk")
    gone = admin.post(
        "/api/collection/delete", json={"track_ids": [dusk], "confirm": True}
    )
    assert gone.status_code in (200, 202), gone.text

    send_all(admin, at, folder)

    assert titles(library(other_device(admin, "mette"))) == ["Noon", "Sunrise"]


def test_an_import_is_not_taken_for_one_that_was_there(
    admin: TestClient, dawn: None, make_audio: AudioFactory
) -> None:
    """Only a Migration merges (ADR-0001)."""
    again = make_audio(
        "mp3", 0.1, title="Dusk", artist="The Larks", album="Dawn", tracknumber="3"
    )
    upload(admin, again)
    add_all(admin)

    assert titles(collection(admin)) == ["Dusk", "Dusk", "Sunrise"]


def test_what_is_put_right_counts_only_the_songs_that_are_sent(
    admin: TestClient, dawn: None, music: Path, add: AddSong
) -> None:
    add(SUNRISE, albumartist="The  Larks")
    add(NOON, albumartist="The  Larks")
    plan = plan_of(admin, scan(admin, music))

    assert plan["tidied"] == [{"old": "The  Larks", "new": "The Larks", "songs": 1}]
    assert left(plan) == {}


def test_which_song_is_which() -> None:
    def song(title: str, number: int | None, seconds: float = 200) -> TrackMetadata:
        return TrackMetadata(
            title=title,
            artist="The Owls",
            album="Night",
            track_number=number,
            seconds=seconds,
        )

    here = [
        song("Moon", 1),
        song("Stars", 2, 100),
        song("Re: Wind", 3, 50),
        song("Untitled", 4, 10),
    ]
    there = SongsThere(SongThere(n, tags) for n, tags in enumerate(here))

    def found(*songs: TrackMetadata) -> list[int | None]:
        matches = there.match([(f"{n}.mp3", s) for n, s in enumerate(songs)])
        return [m and m.track_id for m in matches]

    assert found(song("moon!", 1, 300)) == [0]  # the number, and nearly the title
    assert found(song("Luna", 1, 201)) == [0]  # the number and the length
    assert found(song("Luna", 1, 300)) == [None]
    assert found(song("Re_ Wind", 9, 50)) == [2]  # put right here, or there
    assert found(song("Re_ Wind", 9, 70)) == [None]  # another version
    assert found(song("Stars", None, 170)) == [1]
    assert found(song("", None, 100)) == [None]
    # Each is only one of them.
    assert found(song("Untitled", 5, 10), song("Untitled", 4, 10)) == [None, 3]
    other = replace(here[0], album="Day")
    assert there.match([("1.mp3", other)]) == [None]
