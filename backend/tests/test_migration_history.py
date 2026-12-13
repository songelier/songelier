"""Migration: the listening history from the library file."""

import shutil
from pathlib import Path

import pytest
from conftest import (
    AudioFactory,
    add_all,
    add_songs,
    collection,
    inbox_ids,
    library,
    other_device,
)
from fastapi.testclient import TestClient
from migrating import (
    ARRIVED,
    BOUGHT,
    KNOWN,
    MOON,
    STARS,
    SUNRISE,
    AddSong,
    begin,
    entry,
    member_id,
    move_in,
    own_data,
    scan,
    send_song,
    to_send,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from songelier.migration.listening_history import history_of
from songelier.music.listening_history import SongHistory, add_with_history
from songelier.storage.models import Track, WaitingHistory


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
        "Persistent ID": "A1",
        "Rating": 100,
        "Rating Computed": True,
        "Play Count": -1,
        # Computers whose clock was wrong.
        "Play Date UTC": "2100-01-01T00:00:00",
        "Date Added": "1904-01-01T00:00:00",
    }
    assert history_of([made_up]) == SongHistory(songs=["A1"])
    stars = [history_of([{"Rating": r}]).rating for r in (0, 10, 20, 50, 100)]
    assert stars == [0, 1, 1, 3, 5]
    assert history_of([{"Favorited": True}]).mark == "loved"
    assert history_of([{"Disliked": True}]).mark == "disliked"
