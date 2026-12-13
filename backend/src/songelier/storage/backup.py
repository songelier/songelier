"""Backups of the database: a consistent snapshot every night, onto the NAS
(ADR-0004), and on demand from the CLI.

The snapshot is taken with SQLite's backup API, which is safe while the app
runs, into a file on local disk. Only then is it copied into the backup folder,
under a temporary name renamed when complete: SQLite never works on the NAS,
and a cut-off copy never looks like a backup.
"""

import logging
import shutil
import sqlite3
import threading
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import Engine

from songelier.settings import Settings
from songelier.storage.transcode_cache import TranscodeCache

log = logging.getLogger(__name__)

PREFIX = "songelier-"
STAMP = "%Y-%m-%d_%H%M%S"
# When the nightly backup runs, in the server's local time.
NIGHTLY = time(3, 30)


def take_backup(
    settings: Settings, keep: int | None = None, now: datetime | None = None
) -> Path:
    """Back up the database, then keep only the `keep` newest backups."""
    now = now or datetime.now()
    target = settings.backup_dir / f"{PREFIX}{now.strftime(STAMP)}.db"
    snapshot = settings.database_path.with_name("backup-in-progress.db")
    snapshot.unlink(missing_ok=True)
    source = sqlite3.connect(settings.database_path)
    copy = sqlite3.connect(snapshot)
    try:
        source.backup(copy)
        # One self-contained file, without a write-ahead log beside it.
        copy.execute("PRAGMA journal_mode=DELETE")
    finally:
        copy.close()
        source.close()
    partial = target.with_name(target.name + ".partial")
    shutil.copyfile(snapshot, partial)
    partial.replace(target)
    snapshot.unlink()
    prune(settings.backup_dir, keep or settings.backup_keep)
    return target


def prune(folder: Path, keep: int) -> None:
    """Remove all but the `keep` newest backups, and any cut-off copies."""
    for partial in folder.glob(f"{PREFIX}*.db.partial"):
        partial.unlink()
    for old in sorted(folder.glob(f"{PREFIX}*.db"))[:-keep]:
        old.unlink()


def newest_backup(folder: Path) -> datetime | None:
    """When the newest backup was taken, by its name."""
    names = sorted(p.stem.removeprefix(PREFIX) for p in folder.glob(f"{PREFIX}*.db"))
    try:
        return datetime.strptime(names[-1], STAMP) if names else None
    except ValueError:
        return None


def next_backup(now: datetime) -> datetime:
    """The next nightly backup after `now`."""
    today = datetime.combine(now.date(), NIGHTLY)
    return today if now < today else today + timedelta(days=1)


def backup_due(newest: datetime | None, now: datetime) -> bool:
    """At startup: whether the server missed a nightly backup while down."""
    return newest is None or now - newest > timedelta(days=1)


class NightlyBackup:
    """A thread that backs up the database every night, and at startup when
    the last nightly backup was missed. A failed backup is logged, and
    tried again the next night. It also tidies the transcode cache, at
    startup and after each backup."""

    def __init__(
        self, settings: Settings, engine: Engine, transcode_cache: TranscodeCache
    ) -> None:
        self._settings = settings
        self._engine = engine
        self._transcode_cache = transcode_cache
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        if backup_due(newest_backup(self._settings.backup_dir), datetime.now()):
            self._backup()
        self._tidy()
        while not self._stop.wait(
            (next_backup(datetime.now()) - datetime.now()).total_seconds()
        ):
            self._backup()
            self._tidy()

    def _backup(self) -> None:
        try:
            log.info("Backed up the database to %s", take_backup(self._settings))
        except Exception:
            log.exception("The nightly backup failed")

    def _tidy(self) -> None:
        try:
            tidied = self._transcode_cache.tidy(self._engine)
            if tidied.removed:
                log.info(
                    "Tidied the transcode cache: removed %s copies, %s MB",
                    tidied.removed,
                    tidied.freed // 1_000_000,
                )
        except Exception:
            log.exception("Tidying the transcode cache failed")
