"""Housekeeping for the transcode cache: the FLAC copies of Apple Lossless
for browsers, and the smaller copies for phones (see `Storage`).

Every copy can be made again from its original, so the cache can be tidied
or wiped at any time. Each night, and when the app starts, copies of Tracks
that no longer exist are removed, and with a size cap set, the copies used
least recently go first until the cache fits. A copy's access time records
when it was last used, set by `Storage` each time it serves one.
"""

import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from songelier.settings import Settings
from songelier.storage.models import Track

# A conversion that crashed can leave its temporary file behind.
LEFTOVER_AFTER = 24 * 60 * 60  # seconds


@dataclass(frozen=True)
class Tidied:
    removed: int
    freed: int  # bytes


def tidy(settings: Settings, engine: Engine) -> Tidied:
    """Remove copies of Tracks that no longer exist and leftover temporary
    files, then the least recently used copies while the cache is larger
    than its cap."""
    with Session(engine) as db:
        tracks = set(db.scalars(select(Track.id)))
    now = time.time()
    copies: list[tuple[Path, int, float]] = []  # path, size, last used
    removed = freed = 0
    for path in _files(settings.transcode_cache):
        info = path.stat()
        leftover = path.name.startswith(".") and now - info.st_mtime > LEFTOVER_AFTER
        orphan = path.stem.isdigit() and int(path.stem) not in tracks
        if leftover or orphan:
            path.unlink(missing_ok=True)
            removed, freed = removed + 1, freed + info.st_size
        elif not path.name.startswith("."):
            copies.append((path, info.st_size, info.st_atime))
    cap = settings.transcode_cache_max_bytes
    if cap is not None:
        size = sum(size for _, size, _ in copies)
        for path, copy_size, _ in sorted(copies, key=lambda copy: copy[2]):
            if size <= cap:
                break
            path.unlink(missing_ok=True)
            size -= copy_size
            removed, freed = removed + 1, freed + copy_size
    return Tidied(removed, freed)


def clear(settings: Settings) -> Tidied:
    """Wipe the cache. Songs are converted again on their next play."""
    files = list(_files(settings.transcode_cache))
    freed = sum(path.stat().st_size for path in files)
    for entry in settings.transcode_cache.iterdir():
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            entry.unlink(missing_ok=True)
    return Tidied(len(files), freed)


def _files(folder: Path) -> list[Path]:
    return [path for path in folder.rglob("*") if path.is_file()]
