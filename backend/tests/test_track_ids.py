"""A Track's id is never handed out again once the Track is gone.

The browser caches artwork by id, the player keeps queues of ids, and the
transcode cache is keyed by id: a reused id would show or play another song.
"""

from pathlib import Path

from conftest import WALK_OF_LIFE, AudioFactory, inbox_ids, upload
from fastapi.testclient import TestClient
from sqlalchemy import text

from songelier.settings import Settings
from songelier.storage.db import create_db_engine, upgrade_schema


def test_a_discarded_tracks_id_is_never_used_again(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    upload(michael, make_audio("mp3", **WALK_OF_LIFE))
    (gone,) = inbox_ids(michael)
    michael.post("/api/inbox/discard", json={"track_ids": [gone]})

    upload(michael, make_audio("mp3", **WALK_OF_LIFE))

    (new,) = inbox_ids(michael)
    assert new > gone


TRACK = {
    "title": "Walk of Life",
    "artist": "Dire Straits",
    "album": "Brothers in Arms",
    "album_artist": "",
    "genre": "",
    "compilation": False,
    "has_artwork": False,
    "seconds": 1.0,
    "codec": "mp3",
    "album_key": "brothers in arms\x1fdire straits",
    "path": "Dire Straits/Brothers in Arms/03 Walk of Life.mp3",
    "source_name": "walk.mp3",
    "in_inbox": False,
    "imported_at": "2026-01-01 00:00:00",
}


def test_the_schema_migration_to_stable_ids_keeps_everything(
    tmp_path: Path,
) -> None:
    settings = Settings(database_path=tmp_path / "db.sqlite")
    engine = create_db_engine(settings)
    upgrade_schema(engine, "0006")
    with engine.begin() as db:
        db.execute(
            text(
                "INSERT INTO members (id, username, password_hash, admin, color,"
                " theme, created_at) VALUES (1, 'michael', 'x', 1, 'blue', 'system',"
                " '2026-01-01 00:00:00')"
            )
        )
        columns = ", ".join(TRACK)
        values = ", ".join(f":{c}" for c in TRACK)
        for track_id in (1, 2, 3):
            db.execute(
                text(
                    f"INSERT INTO tracks (id, {columns}) VALUES ({track_id}, {values})"
                ),
                {**TRACK, "path": f"{track_id}.mp3"},
            )
            db.execute(
                text(
                    "INSERT INTO library_entries (member_id, track_id, rating, plays,"
                    " added_at) VALUES (1, :id, 4, 2, '2026-01-01 00:00:00')"
                ),
                {"id": track_id},
            )
        db.execute(text("DELETE FROM tracks WHERE id = 3"))

    upgrade_schema(engine)

    with engine.begin() as db:
        entries = db.execute(
            text("SELECT track_id, rating FROM library_entries ORDER BY track_id")
        ).all()
        assert entries == [(1, 4), (2, 4)]
        found = db.execute(
            text("SELECT rowid FROM track_search WHERE track_search MATCH 'walk*'")
        ).all()
        assert sorted(found) == [(1,), (2,)]
        db.execute(
            text(f"INSERT INTO tracks ({columns}) VALUES ({values})"),
            {**TRACK, "path": "new.mp3"},
        )
        new_id = db.execute(text("SELECT max(id) FROM tracks")).scalar()
        assert new_id == 3  # 3 was deleted before ids were kept; 4 onwards are not
        db.execute(text("DELETE FROM tracks WHERE id = :id"), {"id": new_id})
        db.execute(
            text(f"INSERT INTO tracks ({columns}) VALUES ({values})"),
            {**TRACK, "path": "newer.mp3"},
        )
        assert db.execute(text("SELECT max(id) FROM tracks")).scalar() == 4
        # The search index still follows edits, and foreign keys are on again.
        db.execute(text("UPDATE tracks SET title = 'Money for Nothing' WHERE id = 1"))
        assert db.execute(
            text("SELECT rowid FROM track_search WHERE track_search MATCH 'money*'")
        ).all() == [(1,)]
        assert db.execute(text("PRAGMA foreign_keys")).scalar() == 1
    engine.dispose()
