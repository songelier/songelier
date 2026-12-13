"""The HTTP API seam: fixing the tags of Tracks in the Member's Inbox.

Edits are written into the audio file's own tags (ADR-0003), read back from
the file, and run as a job like an Import.
"""

from pathlib import Path

import mutagen
import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox,
    inbox_ids,
    other_device,
    upload,
)
from fastapi.testclient import TestClient

from songelier.settings import Settings
from songelier.storage.audio_files import read_metadata


def edit(client: TestClient, ids: list[int], **changes: object) -> dict:
    response = client.post(
        "/api/inbox/edit", json={"track_ids": ids, "changes": changes}
    )
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["status"] == "done", job
    return job


def only_file(settings: Settings) -> Path:
    (name,) = files_under(settings.inbox_dir)
    return settings.inbox_dir / name


EVERYTHING = {
    "title": "Walk of Life (Remastered)",
    "artist": "Mark Knopfler",
    "album": "Brothers in Arms (20th Anniversary)",
    "album_artist": "Dire Straits",
    "genre": "Rock & Roll",
    "year": 2005,
    "track_number": 3,
    "track_count": 11,
    "disc_number": 1,
    "disc_count": 2,
    "compilation": True,
}


@pytest.mark.parametrize("fmt", ["mp3", "aac", "alac", "flac"])
def test_every_field_is_written_into_the_file(
    fmt: str, michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio(fmt, **WALK_OF_LIFE))

    edit(michael, inbox_ids(michael), **EVERYTHING)

    metadata = read_metadata(only_file(settings))
    assert metadata is not None
    assert {k: getattr(metadata, k) for k in EVERYTHING} == EVERYTHING
    # The way other players read them, too.
    raw = mutagen.File(only_file(settings))
    assert raw is not None and raw.tags is not None
    if fmt == "mp3":
        assert (str(raw.tags["TPE2"]), str(raw.tags["TPOS"])) == ("Dire Straits", "1/2")
        assert str(raw.tags["TCMP"]) == "1"
    elif fmt == "flac":
        assert raw.tags["TRACKNUMBER"] == ["3"]
        assert raw.tags["TRACKTOTAL"] == ["11"]
        assert raw.tags["DISCTOTAL"] == ["2"]
    else:
        assert raw.tags["trkn"] == [(3, 11)]
        assert raw.tags["disk"] == [(1, 2)]
        assert raw.tags["cpil"] is True
    (album,) = inbox(michael)["albums"]
    assert album["album"] == "Brothers in Arms (20th Anniversary)"
    assert album["compilation"] is True
    assert album["tracks"][0]["title"] == "Walk of Life (Remastered)"


@pytest.mark.parametrize("fmt", ["mp3", "aac", "flac"])
def test_only_the_fields_sent_are_changed_and_empty_ones_are_removed(
    fmt: str, michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio(fmt, **{**WALK_OF_LIFE, "date": "1985-05-13"}))

    edit(michael, inbox_ids(michael), genre="", year=None, track_count=None)

    metadata = read_metadata(only_file(settings))
    assert metadata is not None
    assert (metadata.genre, metadata.year) == ("", None)
    assert (metadata.track_number, metadata.track_count) == (3, None)
    assert metadata.title == "Walk of Life"
    raw = mutagen.File(only_file(settings), easy=True)
    assert raw is not None and raw.tags is not None
    assert "genre" not in raw.tags and "date" not in raw.tags


def test_a_whole_album_is_fixed_at_once_and_filed_under_its_new_tags(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(
        michael,
        make_audio(
            "mp3", title="Rent", album="Actually", albumartist="PSB", tracknumber="2"
        ),
        make_audio(
            "flac",
            title="It's a Sin",
            album="Actually",
            albumartist="Pet Shop Boys",
            tracknumber="1",
        ),
        make_audio(
            "aac",
            title="Always on My Mind",
            album="Actualy",
            tracknumber="1",
            discnumber="2",
        ),
    )
    assert len(inbox(michael)["albums"]) == 3
    assert any(a["warnings"] for a in inbox(michael)["albums"])

    job = edit(
        michael,
        inbox_ids(michael),
        album="Actually (Further Listening)",
        album_artist="Pet Shop Boys",
        disc_count=2,
    )

    assert (job["kind"], job["done"], job["total"]) == ("edit_tags", 3, 3)
    (album,) = inbox(michael)["albums"]
    assert album["album"] == "Actually (Further Listening)"
    assert album["artist"] == "Pet Shop Boys"
    assert not any("another album artist" in w for w in album["warnings"])
    # Each song keeps its own title and number.
    assert [t["title"] for t in album["tracks"]] == [
        "It's a Sin",
        "Rent",
        "Always on My Mind",
    ]

    add_all(michael)

    assert files_under(settings.music_root) == [
        "Pet Shop Boys/Actually (Further Listening)/1-01 It's a Sin.flac",
        "Pet Shop Boys/Actually (Further Listening)/1-02 Rent.mp3",
        "Pet Shop Boys/Actually (Further Listening)/2-01 Always on My Mind.m4a",
    ]


def test_the_inbox_warnings_follow_an_edit(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", album="Ultra"))
    (track,) = inbox(michael)["albums"][0]["tracks"]
    assert track["warnings"] == ["No title", "No artist", "No track number"]

    edit(
        michael,
        [track["id"]],
        title="Barrel of a Gun",
        artist="Depeche Mode",
        track_number=1,
    )

    (track,) = inbox(michael)["albums"][0]["tracks"]
    assert track["warnings"] == []


def test_only_the_owner_can_edit_their_inbox(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(michael)
    mette = other_device(michael, "mette")

    response = mette.post(
        "/api/inbox/edit", json={"track_ids": ids, "changes": {"title": "Mine"}}
    )

    assert response.status_code == 404
    assert inbox(michael)["albums"][0]["tracks"][0]["title"] == "Walk of Life"


def test_tracks_in_the_collection_are_not_edited_here(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    ids = inbox_ids(michael)
    add_all(michael)

    response = michael.post(
        "/api/inbox/edit", json={"track_ids": ids, "changes": {"title": "X"}}
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "changes",
    [{}, {"year": 0}, {"track_number": -1}, {"title": "x" * 501}, {"codec": "mp3"}],
)
def test_nonsense_is_refused(
    changes: dict, michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))

    response = michael.post(
        "/api/inbox/edit", json={"track_ids": inbox_ids(michael), "changes": changes}
    )

    assert response.status_code in (400, 422), response.text
