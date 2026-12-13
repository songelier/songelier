"""Migration: playlists from the library file."""

from pathlib import Path

import pytest
from conftest import add_all, collection, inbox, inbox_ids, library, other_device
from fastapi.testclient import TestClient
from migrating import (
    MOON,
    STARS,
    SUNRISE,
    AddSong,
    begin,
    current,
    entry,
    member_id,
    move_in,
    plan_of,
    report,
    scan,
    send_all,
    send_song,
    to_send,
)

NOON = "The Larks/Dawn/02 Noon.mp3"
DUSK = "The Larks/Dawn/03 Dusk.mp3"
GONE = "The Ducks/Pond/01 Splash.mp3"

# The library file, where each song's id is its place in this list. The Album
# with Moon and Stars is held back, as both have the same number.
PATHS = (SUNRISE, NOON, DUSK, MOON, STARS, GONE)
SUNRISE_ID, NOON_ID, DUSK_ID, MOON_ID, STARS_ID, GONE_ID = range(1, 7)
SONGS = [entry(path, Persistent_ID=f"S{n}") for n, path in enumerate(PATHS, start=1)]


def playlist(name: str, *songs: int, **options: object) -> dict:
    return {
        "Name": name,
        "Playlist Persistent ID": f"P-{name}",
        "Playlist Items": [{"Track ID": n} for n in songs],
        **options,
    }


MIXED = playlist("Mixed", SUNRISE_ID, MOON_ID, NOON_ID, STARS_ID, DUSK_ID)


@pytest.fixture
def folder(music: Path, add: AddSong) -> Path:
    for path in PATHS:
        if path != GONE:
            add(path)
    return music


def migrate(admin: TestClient, folder: Path, *playlists: dict) -> str:
    """Move everything in for mette; the Migration's address."""
    mette = member_id(admin, "mette")
    return move_in(admin, folder, SONGS, list(playlists), member_id=mette)


def playlists(client: TestClient) -> dict[str, list[str]]:
    """The Member's Playlists, with the titles of their songs."""
    found = client.get("/api/playlists").json()["playlists"]
    return {p["name"]: [e["title"] for e in opened(client, p["name"])] for p in found}


def opened(client: TestClient, name: str) -> list[dict]:
    return client.get(at(client, name)).json()["entries"]


def at(client: TestClient, name: str) -> str:
    found = client.get("/api/playlists").json()["playlists"]
    return f"/api/playlists/{next(p['id'] for p in found if p['name'] == name)}"


def add_from_inbox(admin: TestClient, title: str) -> None:
    (song,) = (
        t["id"]
        for a in inbox(admin)["albums"]
        for t in a["tracks"]
        if t["title"] == title
    )
    response = admin.post("/api/inbox/add-to-collection", json={"track_ids": [song]})
    assert response.json()["status"] == "done"


def test_ordinary_playlists_become_the_members_own(
    admin: TestClient, folder: Path
) -> None:
    again = playlist("Again", NOON_ID, SUNRISE_ID, NOON_ID)
    everything = range(1, 6)
    migration = migrate(
        admin,
        folder,
        playlist("Library", *everything, Master=True),
        playlist("Music", *everything, **{"Distinguished Kind": 4}),
        playlist("Trips", *everything, Folder=True),
        again | {"Parent Persistent ID": "P-Trips"},
        playlist("Empty"),
        playlist("Recent", DUSK_ID, **{"Smart Info": b"x"}),
    )

    mette = other_device(admin, "mette")
    assert playlists(mette) == {"Again": ["Noon", "Sunrise", "Noon"]}
    assert playlists(admin) == {}
    made = report(admin, migration)
    assert made["playlists"] == [
        {"name": "Again", "made": True, "songs": 3, "waiting": [], "left_out": []}
    ]
    assert made["plan"]["history"]["smart_playlists"] == ["Recent"]


def test_held_back_songs_take_their_places_when_they_are_added(
    admin: TestClient, folder: Path
) -> None:
    migration = migrate(admin, folder, MIXED)
    mette = other_device(admin, "mette")
    assert playlists(mette) == {"Mixed": ["Sunrise", "Noon", "Dusk"]}
    (listed,) = report(admin, migration)["playlists"]
    assert listed["waiting"] == ["The Owls: Night: Moon", "The Owls: Night: Stars"]

    add_from_inbox(admin, "Stars")

    assert playlists(mette) == {"Mixed": ["Sunrise", "Noon", "Stars", "Dusk"]}
    (listed,) = report(admin, migration)["playlists"]
    assert (listed["songs"], listed["waiting"]) == (4, ["The Owls: Night: Moon"])

    add_all(admin)

    assert playlists(mette) == {"Mixed": ["Sunrise", "Moon", "Noon", "Stars", "Dusk"]}


def test_places_are_found_in_a_playlist_that_was_changed_meanwhile(
    admin: TestClient, folder: Path
) -> None:
    migrate(admin, folder, MIXED, playlist("Emptied", MOON_ID, NOON_ID))
    mette = other_device(admin, "mette")
    sunrise, noon, dusk = opened(mette, "Mixed")
    mixed, emptied = at(mette, "Mixed"), at(mette, "Emptied")
    # Dusk first, Sunrise out, and one of their own at the end.
    move = {"entry_ids": [dusk["entry_id"]], "before": sunrise["entry_id"]}
    mette.post(f"{mixed}/move", json=move)
    mette.post(f"{mixed}/remove", json={"entry_ids": [sunrise["entry_id"]]})
    mette.post(f"{mixed}/add", json={"track_ids": [sunrise["id"]]})
    (only,) = opened(mette, "Emptied")
    mette.post(f"{emptied}/remove", json={"entry_ids": [only["entry_id"]]})
    mette.patch(emptied, json={"name": "Renamed"})
    assert playlists(mette) == {"Mixed": ["Dusk", "Noon", "Sunrise"], "Renamed": []}

    add_all(admin)

    assert playlists(mette) == {
        # Moon came before Noon, as nothing before it is left. Stars follows Noon.
        "Mixed": ["Dusk", "Moon", "Noon", "Stars", "Sunrise"],
        "Renamed": ["Moon"],
    }


def test_a_deleted_playlist_and_a_removed_song_stay_away(
    admin: TestClient, folder: Path
) -> None:
    migrate(admin, folder, MIXED, playlist("Other", MOON_ID, SUNRISE_ID))
    mette = other_device(admin, "mette")
    mette.delete(at(mette, "Other"))
    noon = opened(mette, "Mixed")[1]["id"]
    mette.post("/api/library/remove", json={"track_ids": [noon]})

    add_all(admin)

    assert playlists(mette) == {"Mixed": ["Sunrise", "Moon", "Stars", "Dusk"]}


def test_songs_that_do_not_come_along_are_listed(
    admin: TestClient, folder: Path
) -> None:
    migration = migrate(
        admin,
        folder,
        playlist("Mixed", GONE_ID, MOON_ID, SUNRISE_ID),
        playlist("Pond", GONE_ID),
    )
    moon = inbox_ids(admin)[0]
    admin.post("/api/inbox/discard", json={"track_ids": [moon]})

    mette = other_device(admin, "mette")
    assert playlists(mette) == {"Mixed": ["Sunrise"]}
    splash = "The Ducks: Pond: Splash"
    assert report(admin, migration)["playlists"] == [
        {
            "name": "Mixed",
            "made": True,
            "songs": 1,
            "waiting": [],
            "left_out": [splash, "The Owls: Night: Moon"],
        },
        {
            "name": "Pond",
            "made": False,
            "songs": 0,
            "waiting": [],
            "left_out": [splash],
        },
    ]
    text = admin.get(f"{migration}/report.txt").text
    assert "Mixed: 1 song\n" in text
    assert "Pond: not made, as none of its songs came along" in text
    assert f"Mixed: {splash}" in text


def test_the_same_library_again_completes_a_playlist_and_does_not_double_it(
    admin: TestClient, folder: Path, add: AddSong
) -> None:
    """After a Migration that was stopped when its first Album was there."""
    drops = "The Wrens/Rain/01 Drops.mp3"
    add(drops)
    songs = [*SONGS, entry(drops, Persistent_ID="S7")]
    rain = playlist("Rain", 7)
    mixed = playlist("Mixed", 7, SUNRISE_ID, GONE_ID, 7, NOON_ID)
    michael = member_id(admin, "michael")
    migration = scan(admin, folder, songs, [mixed, rain], member_id=michael)
    begin(admin, migration)
    for song in to_send(admin, migration)[:3]:
        send_song(admin, migration, folder, song)
    admin.post(f"{migration}/stop", json={"keep": True})
    assert playlists(admin) == {"Mixed": ["Sunrise", "Noon"]}
    sunrise = opened(admin, "Mixed")[0]["entry_id"]
    admin.post(f"{at(admin, 'Mixed')}/remove", json={"entry_ids": [sunrise]})

    migration = move_in(admin, folder, songs, [mixed, rain], member_id=michael)

    # What was taken out meanwhile doesn't come back.
    assert playlists(admin) == {"Mixed": ["Drops", "Drops", "Noon"], "Rain": ["Drops"]}
    (listed, _) = report(admin, migration)["playlists"]
    assert (listed["songs"], listed["left_out"]) == (3, ["The Ducks: Pond: Splash"])


def test_stopping_and_removing_leaves_no_playlist(
    admin: TestClient, folder: Path
) -> None:
    mette = member_id(admin, "mette")
    migration = scan(admin, folder, SONGS, [MIXED], member_id=mette)
    begin(admin, migration)
    for song in to_send(admin, migration)[:3]:
        send_song(admin, migration, folder, song)

    admin.post(f"{migration}/stop", json={"keep": False})

    assert playlists(other_device(admin, "mette")) == {}
    assert report(admin, migration)["playlists"] == []


def test_without_a_member_there_are_no_playlists(
    admin: TestClient, folder: Path
) -> None:
    migration = move_in(admin, folder, SONGS, [MIXED])
    add_all(admin)

    assert plan_of(admin, migration)["history"]["playlists"] == ["Mixed"]
    assert report(admin, migration)["playlists"] == []
    assert playlists(admin) == playlists(other_device(admin, "mette")) == {}


def test_a_held_back_album_can_be_added_before_the_migration_is_done(
    admin: TestClient, folder: Path, add: AddSong
) -> None:
    add("The Wrens/Rain/01 Drops.mp3")
    add("The Wrens/Rain/01 Puddles.mp3")
    migration = scan(admin, folder, SONGS, [MIXED], member_id=member_id(admin, "mette"))
    begin(admin, migration)
    mette = other_device(admin, "mette")
    songs = to_send(admin, migration)
    for song in songs[:5]:
        send_song(admin, migration, folder, song)
    add_from_inbox(admin, "Moon")
    sunrise = next(t["id"] for t in library(mette)["tracks"] if t["title"] == "Sunrise")
    mette.post("/api/library/remove", json={"track_ids": [sunrise]})
    assert playlists(mette) == {}

    send_all(admin, migration, folder)

    assert current(admin) is None
    assert playlists(mette) == {"Mixed": ["Moon", "Noon", "Dusk"]}
    assert "Sunrise" in [t["title"] for t in collection(admin)["tracks"]]
