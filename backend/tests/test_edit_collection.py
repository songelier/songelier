"""The HTTP API seam: editing shared metadata in the Collection (ADR-0003).

An edit rewrites the file's tags and moves the file to the path its new tags
call for, as a job. The music folder stays a clean, correctly tagged library:
no stale copies, no overwritten files, no empty folders.
"""

from pathlib import Path

import pytest
from conftest import (
    WALK_OF_LIFE,
    AudioFactory,
    add_all,
    files_under,
    inbox_ids,
    other_device,
    upload,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from songelier.app import create_app
from songelier.models import Job, Track
from songelier.settings import Settings
from songelier.storage import read_metadata


def collection(client: TestClient, **params: object) -> dict:
    response = client.get("/api/collection", params=params)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    return response.json()


def ids_of(client: TestClient) -> list[int]:
    return [t["id"] for t in collection(client)["tracks"]]


def edit(client: TestClient, ids: list[int], **changes: object) -> dict:
    response = client.post(
        "/api/collection/edit", json={"track_ids": ids, "changes": changes}
    )
    assert response.status_code == 202, response.text
    job = response.json()
    assert job["status"] == "done", job
    return job


def brothers(make_audio: AudioFactory, *titles: str) -> list[Path]:
    return [
        make_audio("mp3", **{**WALK_OF_LIFE, "title": title, "tracknumber": str(n)})
        for n, title in enumerate(titles, start=1)
    ]


def test_an_edit_rewrites_the_tags_and_moves_the_file(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    ]

    job = edit(
        michael, ids_of(michael), album="Brothers in Arms (Remastered)", year=1996
    )

    assert job["kind"] == "edit_collection"
    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms (Remastered)/03 Walk of Life.mp3"
    ]
    # The old Album folder is gone, not left empty.
    assert not (settings.music_root / "Dire Straits" / "Brothers in Arms").exists()
    metadata = read_metadata(settings.music_root / files_under(settings.music_root)[0])
    assert metadata is not None
    assert (metadata.album, metadata.year) == ("Brothers in Arms (Remastered)", 1996)
    # Every Member sees it, and the search index follows.
    mette = other_device(michael, "mette")
    (track,) = collection(mette)["tracks"]
    assert track["album"] == "Brothers in Arms (Remastered)"
    assert collection(mette, q="remastered")["total"] == 1
    assert collection(mette, q="brothers in arms 1985")["total"] == 0


def test_any_member_can_edit_the_collection(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    mette = other_device(michael, "mette")

    edit(mette, ids_of(mette), genre="Pub Rock")

    tags = michael.post("/api/collection/tags", json={"ids": ids_of(michael)})
    assert tags.json()["tracks"][0]["genre"] == "Pub Rock"


def test_inbox_tracks_are_edited_in_the_inbox_not_here(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))

    response = michael.post(
        "/api/collection/edit",
        json={"track_ids": inbox_ids(michael), "changes": {"title": "X"}},
    )

    assert response.status_code == 404


def test_renaming_some_songs_of_an_album_splits_it(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, *brothers(make_audio, "So Far Away", "Money for Nothing", "Why"))
    add_all(michael)
    tracks = collection(michael)["tracks"]
    why = next(t["id"] for t in tracks if t["title"] == "Why")

    edit(michael, [why], album="Brothers in Arms (Bonus)")

    albums = michael.get("/api/collection/albums").json()["albums"]
    assert sorted((a["title"], a["songs"]) for a in albums) == [
        ("Brothers in Arms", 2),
        ("Brothers in Arms (Bonus)", 1),
    ]
    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms (Bonus)/03 Why.mp3",
        "Dire Straits/Brothers in Arms/01 So Far Away.mp3",
        "Dire Straits/Brothers in Arms/02 Money for Nothing.mp3",
    ]


def test_a_taken_name_gets_a_number_and_nothing_is_overwritten(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, *brothers(make_audio, "Walk of Life", "Walk of Life (Live)"))
    add_all(michael)
    live = next(t["id"] for t in collection(michael)["tracks"] if "Live" in t["title"])

    edit(michael, [live], title="Walk of Life", track_number=1)

    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms/01 Walk of Life 2.mp3",
        "Dire Straits/Brothers in Arms/01 Walk of Life.mp3",
    ]


def test_a_change_of_case_renames_the_file(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **{**WALK_OF_LIFE, "title": "walk of life"}))
    add_all(michael)

    edit(michael, ids_of(michael), title="Walk of Life")

    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    ]


def test_a_compilation_moves_to_the_compilations_folder_and_back(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    # Finder droppings don't keep an emptied folder alive.
    (
        settings.music_root / "Dire Straits" / "Brothers in Arms" / ".DS_Store"
    ).write_text("")

    edit(michael, ids_of(michael), compilation=True)

    assert files_under(settings.music_root) == [
        "Compilations/Brothers in Arms/03 Walk of Life.mp3"
    ]
    assert not (settings.music_root / "Dire Straits").exists()

    edit(michael, ids_of(michael), compilation=False)

    assert files_under(settings.music_root) == [
        "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    ]


def test_ratings_and_play_counts_stay_with_the_song(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    (track_id,) = ids_of(michael)
    response = michael.patch(f"/api/library/{track_id}", json={"rating": 4})
    assert response.status_code == 200, response.text

    edit(michael, [track_id], title="Walk of Life (Remastered)")

    (track,) = michael.get("/api/library").json()["tracks"]
    assert (track["title"], track["rating"]) == ("Walk of Life (Remastered)", 4)


def test_the_editor_gets_the_tags_of_the_songs_asked_for(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, *brothers(make_audio, "So Far Away", "Money for Nothing"))
    add_all(michael)
    ids = ids_of(michael)

    response = michael.post("/api/collection/tags", json={"ids": ids})

    assert response.status_code == 200, response.text
    tags = response.json()["tracks"]
    assert [t["id"] for t in tags] == ids
    assert tags[0] | {"id": 0} == {
        "id": 0,
        "title": "So Far Away",
        "artist": "Dire Straits",
        "album": "Brothers in Arms",
        "album_artist": "Dire Straits",
        "genre": "Rock",
        "year": 1985,
        "track_number": 1,
        "track_count": None,
        "disc_number": 1,
        "disc_count": 1,
        "compilation": False,
        "has_artwork": False,
    }


def test_a_move_cut_off_by_a_restart_is_finished(
    michael: TestClient, make_audio: AudioFactory, settings: Settings
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)
    (track_id,) = ids_of(michael)
    old = "Dire Straits/Brothers in Arms/03 Walk of Life.mp3"
    new = "Dire Straits/Brothers in Arms (Remastered)/03 Walk of Life.mp3"
    # The app stopped right after moving the file, before saving its new path.
    (settings.music_root / new).parent.mkdir(parents=True)
    (settings.music_root / old).rename(settings.music_root / new)
    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        db.add(
            Job(
                kind="edit_collection",
                status="running",
                payload={
                    "track_ids": [track_id],
                    "changes": {"album": "Brothers in Arms (Remastered)"},
                },
                result={
                    "edited": 0,
                    "moving": {"id": track_id, "from": old, "to": new},
                },
            )
        )
        db.commit()

    with TestClient(create_app(settings), base_url="https://testserver"):
        pass  # starting again finishes the job

    with Session(michael.app.state.engine) as db:  # type: ignore[attr-defined]
        assert db.get_one(Track, track_id).path == new
    assert files_under(settings.music_root) == [new]


@pytest.mark.parametrize("changes", [{}, {"year": 12}, {"path": "/etc/passwd"}])
def test_nonsense_is_refused(
    changes: dict, michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    add_all(michael)

    response = michael.post(
        "/api/collection/edit", json={"track_ids": ids_of(michael), "changes": changes}
    )

    assert response.status_code in (400, 422), response.text
