"""Track ids are never reused: AUTOINCREMENT on tracks.

SQLite reuses the id of the newest deleted row, so a new Track could get the
id of one just discarded, and with it the browser's cached artwork. The table
is rebuilt with AUTOINCREMENT, keeping every id. Dropping the old table drops
the search index triggers from 0005 too, so they are made again.

Revision ID: 0007
Revises: 0006
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = "title, artist, album, album_artist"


def _rebuild_tracks(autoincrement: bool) -> None:
    with op.batch_alter_table(
        "tracks",
        recreate="always",
        table_kwargs={"sqlite_autoincrement": autoincrement},
    ):
        pass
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
    op.execute("INSERT INTO track_search(track_search) VALUES ('rebuild')")


def upgrade() -> None:
    _rebuild_tracks(autoincrement=True)


def downgrade() -> None:
    _rebuild_tracks(autoincrement=False)
