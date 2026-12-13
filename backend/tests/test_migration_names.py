"""Migration: artists' names are corrected, by the list and by the Collection."""

from pathlib import Path

from conftest import AudioFactory, add_songs, collection
from fastapi.testclient import TestClient
from migrating import AddSong, move_in, plan_of, report, scan, send, song, start

from songelier.storage.audio_files import read_metadata


def albums(plan: dict) -> list[tuple[str, str, int]]:
    return [(a["artist"], a["title"], a["songs"]) for a in plan["albums"]]


def test_the_review_lists_corrections_that_can_be_switched_off(
    admin: TestClient,
) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("Led Zepplin/Night/01 Moon.mp3"),
        song("Led Zeppelin/Night/02 Stars.mp3"),
        song("Beatles/Dawn/01 Sunrise.mp3", album_artist="Beatles"),
        song("The Owls of the Barn/Rain/01 Drops.mp3"),
    )

    plan = plan_of(admin, at)
    beatles = {"old": "Beatles", "new": "The Beatles", "songs": 1, "kept": False}
    zeppelin = {"old": "Led Zepplin", "new": "Led Zeppelin", "songs": 1, "kept": False}
    assert plan["names"] == [zeppelin, beatles]
    assert albums(plan) == [
        ("Led Zeppelin", "Night", 2),
        ("The Beatles", "Dawn", 1),
        ("The Owls of the Barn", "Rain", 1),
    ]

    changed = admin.patch(at, json={"keep_names": ["Beatles"]})
    assert changed.json()["keep_names"] == ["Beatles"]
    plan = plan_of(admin, at)
    assert plan["names"] == [zeppelin, beatles | {"kept": True}]
    assert ("Beatles", "Dawn", 1) in albums(plan)


def test_an_album_stays_left_out_when_its_artists_name_changes(
    admin: TestClient,
) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("Beatles/Dawn/01 Sunrise.mp3"),
        song("Beatles/Night/01 Moon.mp3"),
    )
    (dawn, _) = plan_of(admin, at)["albums"]
    admin.patch(at, json={"skip_albums": [dawn["key"], "gone"]})

    for keep, artist in ((["Beatles"], "Beatles"), ([], "The Beatles")):
        changed = admin.patch(at, json={"keep_names": keep}).json()
        plan = plan_of(admin, at)
        (left_out,) = plan["skipped_albums"]
        assert (left_out["title"], left_out["artist"]) == ("Dawn", artist)
        assert changed["skip_albums"] == ["gone", left_out["key"]]
        assert albums(plan) == [(artist, "Night", 1)]


def test_other_names_take_the_spelling_of_the_collection(
    admin: TestClient, music: Path, add: AddSong, make_audio: AudioFactory
) -> None:
    tags = {"artist": "The Barn & Owls", "album": "Dawn"}
    add_songs(admin, make_audio("mp3", title="Sunrise", tracknumber="1", **tags))
    add("Barn and Owls/Dawn/01 Sunrise.mp3")
    add("Barn and Owls/Dawn/02 Noon.mp3")
    add("Barn and Owls/Night/01 Moon.mp3")

    at = move_in(admin, music)

    (name,) = report(admin, at)["plan"]["names"]
    assert (name["old"], name["new"]) == ("Barn and Owls", "The Barn & Owls")
    assert name["songs"] == 2  # the one that is there already isn't changed
    tracks = collection(admin)["tracks"]
    assert {t["artist"] for t in tracks} == {"The Barn & Owls"}
    assert sorted(t["title"] for t in tracks) == ["Moon", "Noon", "Sunrise"]
    text = admin.get(f"{at}/report.txt").text
    assert "Barn and Owls -> The Barn & Owls, 2 songs" in text
    # On the computer nothing changes.
    original = read_metadata(music / "Barn and Owls/Dawn/02 Noon.mp3")
    assert original and original.artist == "Barn and Owls"


def test_an_album_there_under_another_spelling_is_completed(
    admin: TestClient, music: Path, add: AddSong, make_audio: AudioFactory
) -> None:
    tags = {"artist": "Beatles", "album": "Dawn"}
    add_songs(admin, make_audio("mp3", title="Sunrise", tracknumber="1", **tags))
    add("The Beatles/Dawn/01 Sunrise.mp3")
    add("The Beatles/Dawn/02 Noon.mp3")

    plan = plan_of(admin, scan(admin, music))

    (album,) = plan["albums"]
    assert (album["artist"], album["songs"], album["there"]) == ("Beatles", 1, 1)
    assert album["reasons"] == []
    assert plan["names"] == []
