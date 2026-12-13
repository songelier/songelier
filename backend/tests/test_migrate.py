"""Migration: the scan an Admin's page sends, and the plan made of it."""

import json
import plistlib
from pathlib import Path

import pytest
from conftest import AddMember, files_under, log_in, other_device
from fastapi.testclient import TestClient
from make_tag_samples import SAMPLES, check

from songelier.itunes_library import read_library
from songelier.migration_plan import ScannedFile, make_plan
from songelier.settings import Settings
from songelier.storage import TrackMetadata


@pytest.fixture
def admin(client: TestClient, add_member: AddMember) -> TestClient:
    """The client, logged in as the Admin michael. There are another Admin,
    anna, and a Member, mette."""
    add_member("michael", admin=True)
    add_member("anna", admin=True)
    add_member("mette")
    log_in(client, "michael")
    return client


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


# Who can do what


def test_only_admins_can_migrate(admin: TestClient) -> None:
    at = start(admin)
    mette = other_device(admin, "mette")

    for response in (
        mette.get("/api/migrations/current"),
        mette.post("/api/migrations", json={"folder": "Music"}),
        mette.get(f"{at}/plan"),
        mette.post(f"{at}/files", json={}),
        mette.delete(at),
    ):
        assert response.status_code == 403
        assert response.json()["detail"] == "Only Admins can move music in."


def test_another_admin_sees_it_but_cannot_go_on_with_it(admin: TestClient) -> None:
    at = start(admin)
    send(admin, at, song("Dire Straits/Brothers in Arms/03 Walk of Life.mp3"))
    anna = other_device(admin, "anna")

    seen = anna.get("/api/migrations/current").json()["migration"]
    assert (seen["started_by"], seen["mine"], seen["files"]) == ("michael", False, 1)
    assert plan_of(anna, at)["songs"] == 1
    assert anna.post(f"{at}/files", json={}).status_code == 403
    assert anna.patch(at, json={"skip_albums": ["x"]}).status_code == 403
    # One at a time, whoever started it.
    again = anna.post("/api/migrations", json={"folder": "Other"})
    assert again.status_code == 409
    # An Admin who is gone doesn't keep the others from starting one.
    assert anna.delete(at).status_code == 204
    assert anna.get("/api/migrations/current").json() == {"migration": None}
    assert anna.get(f"{at}/plan").status_code == 404
    start(anna)


def test_it_is_for_a_member_or_for_nobody(admin: TestClient) -> None:
    at = start(admin, member_id=member_id(admin, "mette"))

    def chosen() -> int | None:
        return admin.get("/api/migrations/current").json()["migration"]["member_id"]

    assert chosen() == member_id(admin, "mette")
    assert admin.patch(at, json={"member_id": 99}).status_code == 400
    assert admin.patch(at, json={"skip_albums": []}).status_code == 200
    assert chosen() == member_id(admin, "mette")
    assert admin.patch(at, json={"member_id": None}).status_code == 200
    assert chosen() is None


def test_removing_the_member_or_the_admin_keeps_the_migration(
    admin: TestClient,
) -> None:
    start(admin, member_id=member_id(admin, "mette"))
    anna = other_device(admin, "anna")

    for name in ("mette", "michael"):
        gone = anna.delete(f"/api/members/{member_id(anna, name)}")
        assert gone.status_code == 204, gone.text

    seen = anna.get("/api/migrations/current").json()["migration"]
    assert (seen["member_id"], seen["started_by"], seen["mine"]) == (None, None, False)


# The scan


def test_the_scan_is_kept_so_that_only_new_files_are_read(admin: TestClient) -> None:
    at = start(admin)
    walk = song("Dire Straits/Brothers in Arms/03 Walk of Life.mp3")
    money = song("Dire Straits/Brothers in Arms/02 Money for Nothing.mp3")
    send(admin, at, walk, money)
    known = admin.get(f"{at}/files").json()
    assert {f["path"]: (f["size"], f["modified"]) for f in known} == {
        walk["path"]: (5_000_000, 1),
        money["path"]: (5_000_000, 1),
    }

    # One has changed, the other is gone.
    changed = song(
        "Dire Straits/Brothers in Arms/03 Walk of Life.mp3",
        title="Walk of Life (Live)",
        modified=2,
    )
    send(admin, at, changed, gone=(money["path"],))

    assert admin.get(f"{at}/files").json() == [
        {"path": walk["path"], "size": 5_000_000, "modified": 2}
    ]
    assert plan_of(admin, at)["songs"] == 1


def test_it_says_when_the_whole_folder_has_been_scanned(admin: TestClient) -> None:
    at = start(admin)
    before = admin.get("/api/migrations/current").json()["migration"]
    assert before["scanned_at"] is None

    assert admin.post(f"{at}/scanned", json={"other_files": 4}).status_code == 204

    assert admin.get("/api/migrations/current").json()["migration"]["scanned_at"]
    assert plan_of(admin, at)["other_files"] == 4


def test_a_file_that_is_no_library_is_refused(admin: TestClient) -> None:
    at = start(admin)
    for data in (b"<html>", b"", plistlib.dumps({"Songs": []}), plistlib.dumps([])):
        response = admin.post(
            f"{at}/library",
            data={"path": "Music/Library.xml", "modified": "7"},
            files={"file": ("Library.xml", data)},
        )
        assert response.status_code == 400
        assert "isn't an iTunes or Music library file" in response.json()["detail"]


def test_a_library_file_that_is_gone_is_forgotten(admin: TestClient) -> None:
    at = start(admin)
    path = "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    send(admin, at, song(path))
    send_library(admin, at, [entry(path, Album="Brothers in Arms (Remaster)")])
    migration = admin.get("/api/migrations/current").json()["migration"]
    assert migration["library_file"]["path"] == "Music/iTunes Library.xml"
    assert "Brothers in Arms (Remaster)" in reasons(plan_of(admin, at))

    send(admin, at, gone=("Music/iTunes Library.xml",))

    migration = admin.get("/api/migrations/current").json()["migration"]
    assert migration["library_file"] is None
    assert "Brothers in Arms" in reasons(plan_of(admin, at))


# The plan: what is held back


def test_an_album_goes_straight_in_without_a_year_or_a_cover(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song(
            "Dire Straits/Brothers in Arms/03 Walk of Life.mp3",
            year=None,
            has_artwork=False,
        ),
    )

    plan = plan_of(admin, at)

    assert reasons(plan) == {"Brothers in Arms": []}
    assert (plan["no_year"], plan["no_cover"]) == (1, 1)


@pytest.mark.parametrize(
    ("missing", "reason"),
    [
        ({"title": ""}, "No title: 03 Walk of Life.mp3"),
        ({"artist": ""}, "No artist: Walk of Life"),
        ({"album": ""}, "No album: Walk of Life"),
        ({"track_number": None}, "No track number: Walk of Life"),
    ],
)
def test_a_missing_tag_that_places_a_song_holds_its_album_back(
    admin: TestClient, missing: dict, reason: str
) -> None:
    at = start(admin)
    send(
        admin, at, song("Dire Straits/Brothers in Arms/03 Walk of Life.mp3", **missing)
    )

    (album,) = plan_of(admin, at)["albums"]

    assert album["reasons"] == [reason]


def test_one_number_for_different_songs_holds_the_album_back(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("The Owls/Night Flight/01 Dawn.mp3"),
        song("The Owls/Night Flight/01 Dusk.mp3"),
        # On another disc it's fine.
        song("The Owls/Night Flight/01 Noon.mp3", disc_number=2),
    )

    assert reasons(plan_of(admin, at)) == {
        "Night Flight": ["Disc 1, track 1 is several songs: Dawn, Dusk"]
    }


def test_an_album_split_over_album_artists_is_held_back(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("The Owls/Birdsong/01 Dawn.mp3"),
        song("The Larks/Birdsong/02 Dusk.mp3"),
        # Two Albums that happen to have the same title.
        song("The Robins/Greatest Hits/01 First.mp3"),
        song("The Swans/Greatest Hits/01 Second.mp3"),
    )

    albums = {a["artist"]: a["reasons"] for a in plan_of(admin, at)["albums"]}

    split = "Other songs of this Album have another album artist"
    assert albums == {
        "The Owls": [f"{split}: The Larks"],
        "The Larks": [f"{split}: The Owls"],
        "The Robins": [],
        "The Swans": [],
    }


def of(count: int, path: str, **changes: object) -> dict:
    """A song that says how many tracks its Album has."""
    return song(path, track_count=count, **changes)


def joined(admin: TestClient, *files: dict) -> tuple[dict[str, int], list[dict]]:
    """The songs of each Album by its artist, and what was brought together."""
    at = start(admin)
    send(admin, at, *files)
    plan = plan_of(admin, at)
    return {a["artist"]: a["songs"] for a in plan["albums"]}, plan["joined"]


def test_a_song_not_marked_like_the_rest_of_its_compilation_joins_it(
    admin: TestClient,
) -> None:
    albums, together = joined(
        admin,
        of(4, "The Owls/Party/01 Dawn.mp3", compilation=True),
        of(4, "The Larks/Party/02 Dusk.mp3", compilation=True),
        # The rest of the Album needn't be perfect.
        of(9, "The Robins/Party/03 Noon.mp3", compilation=True),
        of(4, "The Wrens/Party/04 Night.mp3"),
    )

    assert albums == {"Compilations": 4}
    assert together == [{"album": "Compilations: Party", "songs": 1}]


def test_a_compilation_that_nobody_marked_is_one_album(admin: TestClient) -> None:
    albums, together = joined(
        admin,
        of(16, "The Owls/Hits/03 Dawn.mp3"),
        of(16, "The Larks/Hits/05 Dusk.mp3"),
        of(16, "The Wrens/Hits/09 Night.mp3"),
    )

    assert albums == {"Compilations": 3}
    assert together == [{"album": "Compilations: Hits", "songs": 2}]


def test_a_guest_doesnt_split_an_artists_album(admin: TestClient) -> None:
    albums, _ = joined(
        admin,
        of(3, "The Owls/Night/01 Dawn.mp3"),
        of(3, "The Owls/Night/02 Dusk.mp3"),
        of(3, "The Owls feat. The Larks/Night/03 Noon.mp3"),
    )

    assert albums == {"The Owls": 3}


@pytest.mark.parametrize(
    "other",
    [
        of(12, "The Larks/Hits/02 Dusk.mp3", album_artist="The Larks"),
        of(12, "The Larks/Hits/01 Dusk.mp3"),
        of(14, "The Larks/Hits/02 Dusk.mp3"),
        song("The Larks/Hits/02 Dusk.mp3"),
        of(12, "The Larks/Hits/02 Dusk.mp3", track_number=None),
    ],
    ids=[
        "another album artist",
        "a number in use",
        "another length",
        "no length",
        "no number",
    ],
)
def test_albums_are_not_joined_when_it_isnt_clear(
    admin: TestClient, other: dict
) -> None:
    albums, together = joined(
        admin, of(12, "The Owls/Hits/01 Dawn.mp3", compilation=True), other
    )

    assert albums == {"Compilations": 1, "The Larks": 1}
    assert together == []


# The plan: what is put right


def test_tags_are_tidied_and_a_missing_year_filled_in(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("The Wrens/Nest/01 One.mp3", artist="The Wrens \x96 ", genre="255"),
        song("The Wrens/Nest/02 Two  nests.mp3", year=None),
    )

    plan = plan_of(admin, at)

    (album,) = plan["albums"]
    assert (album["artist"], album["songs"], album["reasons"]) == ("The Wrens", 2, [])
    assert plan["tidied"] == [
        {"old": "The Wrens \x96 ", "new": "The Wrens", "songs": 1},
        {"old": "Two  nests", "new": "Two nests", "songs": 1},
    ]
    assert plan["genres_cleared"] == 1
    assert plan["years"] == [{"album": "The Wrens: Nest", "songs": 1}]
    assert plan["no_year"] == 0


def test_the_best_file_of_a_song_is_used(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("The Ducks/Water/03 Splash.mp3"),
        song("Copy/The Ducks/Water/03 Splash.mp3", size=9_000_000),
        song("Other/The Ducks/Water/03 Splash.m4a", codec="alac"),
        # The same song on another Album stays.
        song("The Ducks/Greatest Hits/01 Splash.mp3"),
    )

    plan = plan_of(admin, at)

    assert plan["songs"] == 2
    assert left(plan) == {
        "The same song twice in an Album: the best file is used": [
            "Music/Copy/The Ducks/Water/03 Splash.mp3",
            "Music/The Ducks/Water/03 Splash.mp3",
        ]
    }


def test_a_picture_next_to_the_songs_counts_as_the_cover(admin: TestClient) -> None:
    at = start(admin)
    cover = {"path": "Music/The Ducks/Water/cover.jpg", "size": 9, "modified": 1}
    send(
        admin,
        at,
        song("The Ducks/Water/03 Splash.mp3", has_artwork=False),
        cover,
    )

    plan = plan_of(admin, at)

    assert plan["no_cover"] == 0
    assert plan["left_behind"] == []


# The plan: what is left behind


def other(path: str, **changes: object) -> dict:
    """A file without tags the page could read."""
    return {"path": f"Music/{path}", "size": 9, "modified": 1} | changes


def test_without_a_library_file_the_files_say_what_they_are(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("DR/P1/01 Episode.mp3", genre="Podcast"),
        song("Podcasts/DR/P1/02 Episode.mp3"),
        song("Writer/Book/01 Kapitel 1.mp3", genre="Lydbog"),
        song("The Larks/Videos/01 Song.mp4", has_video=True),
        # A chapter's picture doesn't make a song a video.
        song("The Larks/Evening/01 Song.m4a", has_video=True),
        other("Movies/Holiday.m4v"),
        other("Novel.m4b"),
        other("Bought.m4p"),
        other("Wave.wav"),
        other("Broken.mp3"),
    )

    plan = plan_of(admin, at)

    assert reasons(plan) == {"Evening": []}
    assert left(plan) == {
        "Copy-protected songs": ["Music/Bought.m4p"],
        "Formats Songelier doesn't play": ["Music/Wave.wav"],
        "Files that can't be read": ["Music/Broken.mp3"],
        "Podcasts": [
            "Music/DR/P1/01 Episode.mp3",
            "Music/Podcasts/DR/P1/02 Episode.mp3",
        ],
        "Videos": ["Music/Movies/Holiday.m4v", "Music/The Larks/Videos/01 Song.mp4"],
        "Audiobooks": ["Music/Novel.m4b", "Music/Writer/Book/01 Kapitel 1.mp3"],
    }


def test_the_library_file_knows_what_the_files_are(admin: TestClient) -> None:
    at = start(admin)
    files = [f"X/Y/0{n} Song {n}.mp3" for n in range(1, 6)]
    send(admin, at, *(song(path) for path in files))
    send_library(
        admin,
        at,
        [
            entry(files[0], Podcast=True),
            entry(files[1], Has_Video=True),
            entry(files[2], Protected=True),
            entry(files[3], Genre="Audiobook"),
            entry(files[4]),
            entry("Gone/Away/01 Lost.mp3"),
            {"Track Type": "URL", "Name": "P3", "Location": "http://dr.dk/p3"},
        ],
    )

    plan = plan_of(admin, at)

    assert plan["songs"] == 1
    assert left(plan) == {
        "Copy-protected songs": [f"Music/{files[2]}"],
        "Songs in the library file that have no file here": ["Gone: Away: Lost"],
        "Podcasts": [f"Music/{files[0]}"],
        "Videos": [f"Music/{files[1]}"],
        "Audiobooks": [f"Music/{files[3]}"],
        "Web streams": ["P3"],
    }


# The library file


def test_its_tags_overrule_the_songs_own(admin: TestClient) -> None:
    at = start(admin)
    path = "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    send(admin, at, song(path, title="walk of life", album="BIA", year=None))
    send_library(admin, at, [entry(path, Album_Artist="The Band")])

    (album,) = plan_of(admin, at)["albums"]

    assert (album["title"], album["artist"]) == ("Brothers in Arms", "The Band")


def test_songs_are_found_although_the_folder_moved() -> None:
    library = read_library(
        library_xml(
            [
                entry("Søren/Début/01 Hello.mp3"),
                entry("Søren/Post/01 Again.mp3"),
                # Moved by itself, and said to be that song.
                entry("Wrong/Place/05 Wandering.mp3"),
                # The same name, but another song.
                entry("X/Y/09 Intro.mp3"),
                # The same file a second time.
                entry("Søren/Post/01 Again.mp3"),
            ]
        )
    )
    paths = {
        # The way a Mac's disk writes accents, and other capitals.
        "Søren/Début/01 HELLO.mp3": "Hello",
        "Søren/Post/01 Again.mp3": "Again",
        "Others/Elsewhere/05 Wandering.mp3": "Wandering",
        "Someone/Else/09 Intro.mp3": "Other",
    }

    plan = make_plan(
        [
            ScannedFile(path, 9, TrackMetadata(title=title, artist="Own tags"))
            for path, title in paths.items()
        ],
        library,
    )

    found = {
        s.file.path: [e["Location"].rsplit("/")[-1] for e in s.entries]
        for s in plan.songs
    }
    hello, again, wandering, intro = paths
    assert found == {
        hello: ["01%20Hello.mp3"],
        again: ["01%20Again.mp3", "01%20Again.mp3"],
        wandering: ["05%20Wandering.mp3"],
        intro: [],
    }
    assert plan.left_behind == {
        "Songs in the library file that have no file here": ["X: Y: Intro"]
    }


def test_the_review_tells_what_listening_history_there_is(admin: TestClient) -> None:
    at = start(admin)
    path = "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    second = "Dire Straits/Brothers in Arms/02 Money for Nothing.mp3"
    send(admin, at, song(path), song(second))
    assert plan_of(admin, at)["history"] is None
    items = [{"Track ID": 1}]
    send_library(
        admin,
        at,
        [
            entry(path, Play_Count=3, Rating=80, Loved=True),
            entry(second, Rating=80, Rating_Computed=True),
        ],
        [
            {"Name": "Library", "Master": True, "Playlist Items": items},
            {"Name": "Music", "Distinguished Kind": 4, "Playlist Items": items},
            {"Name": "Holidays", "Folder": True, "Playlist Items": items},
            {"Name": "Summer", "Playlist Items": items},
            {"Name": "Empty"},
            {"Name": "Recent", "Smart Info": b"x", "Playlist Items": items},
        ],
    )

    assert plan_of(admin, at)["history"] == {
        "played": 1,
        "rated": 1,
        "marked": 1,
        "playlists": ["Summer"],
        "smart_playlists": ["Recent"],
    }


# Choosing


def test_folders_and_albums_can_be_left_out(admin: TestClient) -> None:
    at = start(admin)
    send(
        admin,
        at,
        song("The Ducks/Water/03 Splash.mp3"),
        song("The Ducks/Waves/01 Ripple.mp3"),
        song("The Larks/Morning/01 First.mp3"),
    )
    plan = plan_of(admin, at)
    assert plan["folders"] == [
        {"path": "Music", "songs": 3},
        {"path": "Music/The Ducks", "songs": 2},
        {"path": "Music/The Ducks/Water", "songs": 1},
        {"path": "Music/The Ducks/Waves", "songs": 1},
        {"path": "Music/The Larks", "songs": 1},
        {"path": "Music/The Larks/Morning", "songs": 1},
    ]
    (morning,) = [a["key"] for a in plan["albums"] if a["artist"] == "The Larks"]

    choice = {
        "skip_folders": ["Music/The Ducks/Water"],
        "skip_albums": [morning],
    }
    assert admin.patch(at, json=choice).status_code == 200

    plan = plan_of(admin, at)
    assert [a["title"] for a in plan["albums"]] == ["Waves"]
    assert [a["title"] for a in plan["skipped_albums"]] == ["Morning"]
    assert len(plan["folders"]) == 6
    # Remembered.
    seen = admin.get("/api/migrations/current").json()["migration"]
    assert {k: seen[k] for k in choice} == choice


def test_a_plan_changes_nothing(admin: TestClient, settings: Settings) -> None:
    at = start(admin)
    send(admin, at, song("The Ducks/Water/03 Splash.mp3"))

    plan_of(admin, at)

    assert files_under(settings.music_root) == []
    assert admin.get("/api/collection").json()["total"] == 0
    assert admin.get("/api/inbox").json()["count"] == 0


# Reading tags


def test_the_samples_for_the_page_say_what_the_server_reads(tmp_path: Path) -> None:
    """The frontend's tests hold the page to the same list."""
    samples = json.loads(SAMPLES.read_text())

    assert len(samples) > 20
    assert check(samples, tmp_path) == {n: s["server"] for n, s in samples.items()}
