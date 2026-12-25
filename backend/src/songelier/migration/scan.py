"""The first half of a Migration: what the page finds in the folder, and what the
Admin chooses. Nothing is sent or changed yet."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from songelier.errors import Conflict, Refused
from songelier.migration.itunes_library import read_library
from songelier.migration.review import work_out
from songelier.storage.models import Member, Migration, MigrationFile

BEGUN = "The music of this Migration is being sent already."


def check_scanning(migration: Migration) -> None:
    """Only before the sending can it still be scanned, changed or forgotten."""
    if migration.status != "scan":
        raise Conflict(BEGUN)


def under_way(db: Session) -> Migration | None:
    """The Migration that hasn't ended yet. There is one at a time, besides a
    round of the Watched folder."""
    return db.scalar(
        select(Migration)
        .where(Migration.finished_at.is_(None), Migration.watched.is_(False))
        .limit(1)
    )


def round_under_way(db: Session) -> Migration | None:
    """The round of the Watched folder that hasn't ended yet, if one hasn't."""
    return db.scalar(
        select(Migration)
        .where(Migration.finished_at.is_(None), Migration.watched)
        .limit(1)
    )


def start(db: Session, admin: Member, member_id: int | None, folder: str) -> Migration:
    """A new Migration of a folder, for a Member or for nobody. Commits."""
    _check_member(db, member_id)
    if under_way(db) is not None:
        raise Conflict("There is a Migration under way already.")
    migration = Migration(started_by_id=admin.id, member_id=member_id, folder=folder)
    db.add(migration)
    db.commit()
    return migration


def _check_member(db: Session, member_id: int | None) -> None:
    if member_id is not None and db.get(Member, member_id) is None:
        raise Refused("There is no such Member.")


def change(db: Session, migration: Migration, changes: dict[str, Any]) -> None:
    """Change whose music it is, or what is left out or kept as it is. Commits."""
    changes = dict(changes)
    _check_member(db, changes.get("member_id"))
    if "keep_names" in changes and "skip_albums" not in changes:
        _keep_names(db, migration, changes.pop("keep_names"))
    for name, value in changes.items():
        setattr(migration, name, value)
    db.commit()


def _keep_names(db: Session, migration: Migration, names: list[str]) -> None:
    """Change which names stay as they are. An Album's key has its artist in it,
    so the Albums that are unticked are found again by their songs."""
    if not migration.skip_albums:
        migration.keep_names = names
        return
    _, before = work_out(db, migration)
    unticked = {s.file.path for a in before.left_out for s in a.songs}
    found = {a.key for a in before.left_out}
    others = [key for key in migration.skip_albums if key not in found]
    migration.skip_albums = others
    migration.keep_names = names
    _, after = work_out(db, migration)
    migration.skip_albums = others + [
        album.key
        for album in after.albums + after.complete
        if all(s.file.path in unticked for s in album.all_songs)
    ]


def add_files(
    db: Session,
    migration: Migration,
    files: list[dict[str, Any]],
    gone: Iterable[str],
) -> None:
    """Keep what the page found: files that are new or have changed, and paths
    that are no longer there. Commits."""
    if files:
        new = insert(MigrationFile)
        db.execute(
            new.on_conflict_do_update(
                index_elements=["migration_id", "path"],
                set_={
                    name: new.excluded[name]
                    for name in ("size", "modified", "tags", "has_video")
                },
            ),
            [{"migration_id": migration.id, **file} for file in files],
        )
    gone = set(gone)
    if gone:
        db.execute(
            delete(MigrationFile).where(
                MigrationFile.migration_id == migration.id, MigrationFile.path.in_(gone)
            )
        )
    if migration.library_file and migration.library_file["path"] in gone:
        migration.library_file = migration.library = None
    db.commit()


def add_library(
    db: Session, migration: Migration, path: str, modified: int, data: bytes
) -> None:
    """Keep the library file in the folder, in place of one there was. Commits."""
    migration.library = read_library(data)
    migration.library_file = {"path": path, "size": len(data), "modified": modified}
    db.commit()
