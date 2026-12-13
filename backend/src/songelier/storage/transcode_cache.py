"""The transcode cache: the FLAC copies of Apple Lossless for browsers, and the
smaller copies for phones.

It has one folder per output format, with a file per Track named by its id.
Every copy can be made again from its original, so the cache can be tidied
or wiped at any time. Each night, and when the app starts, copies of Tracks
that no longer exist are removed, and with a size cap set, the copies used
least recently go first until the cache fits.
"""

import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from songelier.settings import Settings
from songelier.storage.ffmpeg import Conversions
from songelier.storage.models import Track

# The formats phone apps may ask for a smaller copy in, named as Track.codec
# names the codec: ffmpeg's encoder, container and the file extension.
CONVERSIONS = {
    "mp3": ("libmp3lame", "mp3", "mp3"),
    "aac": ("aac", "ipod", "m4a"),
    "opus": ("libopus", "ogg", "opus"),
}
# A conversion that crashed can leave its temporary file behind, whose name
# starts with a dot (`ffmpeg.convert`).
LEFTOVER_AFTER = 24 * 60 * 60  # seconds


@dataclass(frozen=True)
class Tidied:
    removed: int
    freed: int  # bytes


class TranscodeCache:
    """The converted copies of songs, for one installation."""

    def __init__(self, settings: Settings) -> None:
        self._folder = settings.transcode_cache
        self._max_bytes = settings.transcode_cache_max_bytes
        self._conversions = Conversions()

    def flac_version(self, track_id: int, original: Path) -> Path:
        """A FLAC copy of an Apple Lossless file, which most browsers can't
        play. Made with ffmpeg on first use.

        Raises TranscodeError when ffmpeg can't convert the file."""
        target = self._folder / "flac" / f"{track_id}.flac"
        return self._converted(original, "alac", target, ["-c:a", "flac"])

    def smaller_version(
        self, track_id: int, original: Path, codec: str, format: str, kbps: int
    ) -> Path:
        """A copy of a Track at a lower bitrate or in another format, for a
        phone on mobile data (`CONVERSIONS`). Made with ffmpeg on first use,
        with one folder per format and bitrate.

        Raises TranscodeError when ffmpeg can't convert the file."""
        encoder, muxer, extension = CONVERSIONS[format]
        target = self._folder / f"{format}-{kbps}" / f"{track_id}.{extension}"
        options = ["-c:a", encoder, "-b:a", f"{kbps}k", "-f", muxer]
        if muxer == "ipod":  # MP4: the index first, so playing starts at once
            options[-2:-2] = ["-movflags", "+faststart"]
        return self._converted(original, codec, target, options)

    def _converted(
        self, original: Path, codec: str, target: Path, options: list[str]
    ) -> Path:
        """The copy, made with ffmpeg's options if it isn't there yet."""
        if target.exists():
            # Its access time records when it was last used, for the size cap;
            # set here, as the NAS may not.
            os.utime(target, ns=(time.time_ns(), target.stat().st_mtime_ns))
        else:
            self._conversions.make(original, codec, target, options)
        return target

    def forget(self, track_id: int) -> None:
        """Delete a Track's copies, in every format."""
        for copy in self._folder.glob(f"*/{track_id}.*"):
            copy.unlink(missing_ok=True)

    def tidy(self, engine: Engine) -> Tidied:
        """Remove copies of Tracks that no longer exist and leftover temporary
        files, then the least recently used copies while the cache is larger
        than its cap."""
        with Session(engine) as db:
            tracks = set(db.scalars(select(Track.id)))
        now = time.time()
        copies: list[tuple[Path, int, float]] = []  # path, size, last used
        removed = freed = 0
        for path in self._files():
            info = path.stat()
            leftover = (
                path.name.startswith(".") and now - info.st_mtime > LEFTOVER_AFTER
            )
            orphan = path.stem.isdigit() and int(path.stem) not in tracks
            if leftover or orphan:
                path.unlink(missing_ok=True)
                removed, freed = removed + 1, freed + info.st_size
            elif not path.name.startswith("."):
                copies.append((path, info.st_size, info.st_atime))
        if self._max_bytes is not None:
            size = sum(size for _, size, _ in copies)
            for path, copy_size, _ in sorted(copies, key=lambda copy: copy[2]):
                if size <= self._max_bytes:
                    break
                path.unlink(missing_ok=True)
                size -= copy_size
                removed, freed = removed + 1, freed + copy_size
        return Tidied(removed, freed)

    def clear(self) -> Tidied:
        """Wipe the cache. Songs are converted again on their next play."""
        files = self._files()
        freed = sum(path.stat().st_size for path in files)
        for entry in self._folder.iterdir():
            if entry.is_dir():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
        return Tidied(len(files), freed)

    def _files(self) -> list[Path]:
        return [path for path in self._folder.rglob("*") if path.is_file()]
