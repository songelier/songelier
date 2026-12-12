"""track search: an FTS5 index over title, artist, album and album artist

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-11 14:00:00

The index takes its text from the tracks table (an external-content FTS5
table) and triggers keep it in step whenever a Track is created, edited or
deleted, by any code path. "unicode61 remove_diacritics 2" lets "hornet"
find "Hörnet".
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = "title, artist, album, album_artist"


def upgrade() -> None:
    op.execute(
        f"""
        CREATE VIRTUAL TABLE track_search USING fts5(
            {COLUMNS},
            content='tracks',
            content_rowid='id',
            tokenize='unicode61 remove_diacritics 2'
        )
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER track_search_insert AFTER INSERT ON tracks BEGIN
            INSERT INTO track_search(rowid, {COLUMNS})
            VALUES (new.id, new.title, new.artist, new.album, new.album_artist);
        END
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER track_search_delete AFTER DELETE ON tracks BEGIN
            INSERT INTO track_search(track_search, rowid, {COLUMNS})
            VALUES ('delete', old.id, old.title, old.artist, old.album,
                    old.album_artist);
        END
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER track_search_update
        AFTER UPDATE OF {COLUMNS} ON tracks BEGIN
            INSERT INTO track_search(track_search, rowid, {COLUMNS})
            VALUES ('delete', old.id, old.title, old.artist, old.album,
                    old.album_artist);
            INSERT INTO track_search(rowid, {COLUMNS})
            VALUES (new.id, new.title, new.artist, new.album, new.album_artist);
        END
        """
    )
    # Index the Tracks already there.
    op.execute("INSERT INTO track_search(track_search) VALUES ('rebuild')")


def downgrade() -> None:
    for trigger in ("insert", "delete", "update"):
        op.execute(f"DROP TRIGGER track_search_{trigger}")
    op.execute("DROP TABLE track_search")
