"""The HTTP API seam: Import into the Inbox, adding to the Collection, Library."""

import zipfile
from io import BytesIO
from pathlib import Path

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox,
    inbox_ids,
    library,
    other_device,
    upload,
)
from fastapi.testclient import TestClient

from songelier.settings import Settings


def test_imported_files_land_in_the_inbox_not_the_collection(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    result = upload(
        miles,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio(
            "flac", **{**WALK_OF_LIFE, "title": "So Far Away", "tracknumber": "1"}
        ),
        make_audio(
            "alac", **{**WALK_OF_LIFE, "title": "Why Worry", "tracknumber": "5"}
        ),
    )

    assert result == {"added": 3, "skipped": [], "ignored": []}
    (album,) = inbox(miles)["albums"]
    assert album["album"] == "Brothers in Arms"
    assert album["artist"] == "Dire Straits"
    assert [t["title"] for t in album["tracks"]] == [
        "So Far Away",
        "Walk of Life",
        "Why Worry",
    ]
    assert inbox(miles)["count"] == 3
    assert len(files_under(settings.inbox_dir)) == 3
    assert files_under(settings.music_root) == []
    assert library(miles)["total"] == 0


def test_files_that_are_not_audio_are_ignored(
    miles: TestClient, tmp_path: Path, settings: Settings
) -> None:
    notes = tmp_path / "liner notes.pdf"
    notes.write_bytes(b"%PDF-1.4 not audio")

    result = upload(miles, notes)

    assert result == {"added": 0, "skipped": [], "ignored": ["liner notes.pdf"]}
    assert files_under(settings.inbox_dir) == []


def test_an_inbox_is_private(miles: TestClient, make_audio: AudioFactory) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(miles)
    maud = other_device(miles, "maud")

    assert inbox(maud) == {"count": 0, "albums": []}
    for action in ("discard", "add-to-collection"):
        response = maud.post(f"/api/inbox/{action}", json={"track_ids": ids})
        assert response.status_code == 404
    assert inbox_ids(miles) == ids


def test_the_inbox_warns_about_missing_tags(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("flac"))

    (album,) = inbox(miles)["albums"]
    assert album["warnings"] == ["No artwork", "No year"]
    assert album["tracks"][0]["warnings"] == [
        "No title",
        "No artist",
        "No album",
        "No track number",
    ]


def test_the_inbox_warns_about_albums_that_disagree(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        miles,
        make_audio("mp3", title="Rent", album="Actually", albumartist="Pet Shop Boys"),
        make_audio("mp3", title="Heart", album="Actually", albumartist="PSB"),
    )

    warnings = {a["artist"]: a["warnings"] for a in inbox(miles)["albums"]}
    assert (
        "Other Tracks of this album have another album artist: PSB"
        in warnings["Pet Shop Boys"]
    )


def test_the_inbox_warns_when_an_album_is_already_in_the_collection(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)
    maud = other_device(miles, "maud")

    upload(maud, make_audio("flac", **{**WALK_OF_LIFE, "albumartist": "dire straits"}))

    (album,) = inbox(maud)["albums"]
    assert "Already in the Collection, Imported by miles" in album["warnings"]
    assert (
        "dire straits is spelled Dire Straits in the Collection" in (album["warnings"])
    )


def test_a_name_the_collection_has_in_two_ways_is_right_in_both(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    artists = ("The Owls", "The Owls", "Owls")
    for n, artist in enumerate(artists, start=1):
        upload(miles, make_audio("mp3", title=f"Song {n}", artist=artist))
    add_all(miles)

    for n, artist in enumerate(("The Owls", "Owls", "owls", "Owls, The")):
        upload(miles, make_audio("mp3", artist=artist, album=f"Album {n}"))

    spelled = {
        a["artist"]: [w for w in a["warnings"] if "is spelled" in w]
        for a in inbox(miles)["albums"]
    }
    assert spelled == {
        "The Owls": [],
        "Owls": [],
        "owls": ["owls is spelled The Owls in the Collection"],
        "Owls, The": ["Owls, The is spelled The Owls in the Collection"],
    }


def test_discarding_removes_tracks_and_files(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE), make_audio("flac"))
    keep, junk = inbox_ids(miles)

    response = miles.post("/api/inbox/discard", json={"track_ids": [junk]})

    assert response.json() == {"discarded": 1}
    assert inbox_ids(miles) == [keep]
    assert len(files_under(settings.inbox_dir)) == 1


def test_adding_to_the_collection_files_music_by_album_artist_and_album(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        miles,
        make_audio("mp3", **WALK_OF_LIFE),
        make_audio(
            "flac",
            title="Rush",
            artist="Depeche Mode",
            album="Songs of Faith and Devotion (Deluxe)",
            tracknumber="2",
            discnumber="2/2",
        ),
        make_audio(
            "mp3",
            title="Doctorin' the Tardis",
            artist="The KLF",
            album="Now 14",
            tracknumber="7",
            compilation="1",
        ),
        make_audio("alac", title="AC/DC: Live?", artist="Various", album="Odds"),
        make_audio("flac"),
    )

    add_all(miles)

    assert files_under(settings.music_root) == [
        "Compilations/Now 14/07 Doctorin' the Tardis.mp3",
        "Depeche Mode/Songs of Faith and Devotion (Deluxe)/2-02 Rush.flac",
        "Dire Straits/Brothers in Arms/03 Walk of Life.mp3",
        "Unknown Artist/Unknown Album/005-flac.flac",
        "Various/Odds/AC_DC_ Live_.m4a",
    ]
    assert files_under(settings.inbox_dir) == []
    assert inbox(miles)["count"] == 0
    assert library(miles)["total"] == 5


def test_importing_the_same_files_again_never_deduplicates_or_overwrites(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    song = make_audio("mp3", **WALK_OF_LIFE)
    upload(miles, song)
    add_all(miles)
    first = settings.music_root / "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    before = first.read_bytes()

    upload(miles, song)
    add_all(miles)

    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms/03 Walk of Life 2.mp3",
        "Dire Straits/Brothers in Arms/03 Walk of Life.mp3",
    ]
    assert first.read_bytes() == before
    tracks = library(miles)["tracks"]
    assert [t["title"] for t in tracks] == ["Walk of Life", "Walk of Life"]
    assert tracks[0]["id"] != tracks[1]["id"]


def test_a_library_only_shows_the_members_own_tracks(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(miles, make_audio("mp3", **WALK_OF_LIFE))
    add_all(miles)

    assert library(miles)["total"] == 1
    assert library(other_device(miles, "maud")) == {
        "total": 0,
        "total_albums": 0,
        "total_seconds": 0,
        "tracks": [],
    }


def test_the_library_is_sorted_and_paged(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    upload(
        miles,
        make_audio("mp3", title="Rent", artist="Pet Shop Boys", album="Actually"),
        make_audio("mp3", title="enjoy the Silence", artist="Depeche Mode", seconds=2),
        make_audio("mp3", title="Walk of Life", artist="Dire Straits"),
    )
    add_all(miles)

    def titles(**params: object) -> list[str]:
        return [t["title"] for t in library(miles, **params)["tracks"]]

    assert titles() == ["enjoy the Silence", "Walk of Life", "Rent"]  # by artist
    assert titles(sort="title") == ["enjoy the Silence", "Rent", "Walk of Life"]
    assert titles(sort="title", descending=True) == [
        "Walk of Life",
        "Rent",
        "enjoy the Silence",
    ]
    assert titles(sort="seconds", descending=True)[0] == "enjoy the Silence"
    page = library(miles, sort="title", offset=1, limit=1)
    assert page["total"] == 3
    assert page["total_seconds"] == pytest.approx(4, abs=0.2)
    assert [t["title"] for t in page["tracks"]] == ["Rent"]
    assert miles.get("/api/library", params={"sort": "colour"}).status_code == 422


def test_a_compilation_flag_spelled_true_counts(
    miles: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        miles,
        make_audio(
            "flac",
            title="Doctorin' the Tardis",
            artist="The KLF",
            album="Now 14",
            tracknumber="7",
            compilation="True",
        ),
    )

    add_all(miles)

    assert files_under(settings.music_root) == [
        "Compilations/Now 14/07 Doctorin' the Tardis.flac"
    ]


def test_the_inbox_warns_about_an_album_without_a_year(
    miles: TestClient, make_audio: AudioFactory
) -> None:
    undated = {k: v for k, v in WALK_OF_LIFE.items() if k != "date"}
    upload(miles, make_audio("mp3", **undated))

    (album,) = inbox(miles)["albums"]
    assert "No year" in album["warnings"]


LONG = "Symphony No. 9 in D minor, Op. 125 'Choral': IV. Finale. " * 3


@pytest.mark.parametrize("title", [LONG, "交響曲第九番" * 20])
def test_long_names_are_shortened_but_keep_their_extension(
    miles: TestClient, make_audio: AudioFactory, settings: Settings, title: str
) -> None:
    song = make_audio("flac", **{**WALK_OF_LIFE, "title": title, "artist": title})
    archive = BytesIO()
    with zipfile.ZipFile(archive, "w") as packed:
        packed.writestr("01.flac", song.read_bytes())

    response = miles.post(
        "/api/inbox",
        files=[
            ("files", (f"{title}.FLAC", song.read_bytes())),
            ("files", (f"{title}.zip", archive.getvalue())),
        ],
    )

    assert response.json()["result"] == {"added": 2, "skipped": [], "ignored": []}
    add_all(miles)
    names = [Path(f).name for f in files_under(settings.music_root)]
    assert len(names) == 2
    assert all(n.endswith(".flac") for n in names)
    # What Linux allows, "name 2.ext" included.
    assert all(len(n.encode()) <= 255 for n in names)
    track_id = library(miles)["tracks"][0]["id"]
    stream = miles.get(f"/api/tracks/{track_id}/stream")
    assert stream.headers["content-type"] == "audio/flac"
