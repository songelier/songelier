"""Where files go: the music folder and the Inbox folder, with zips and disk space.
What is inside audio files is in `audio_files.py`, and converted copies of them are
in `transcode_cache.py`.

The music folder is laid out by album artist and Album, a clean, correctly tagged
library at all times (ADR-0002, ADR-0003). Files wait in the Inbox folder,
outside it, until they are added to the Collection (ADR-0005).
"""

import re
import shutil
import uuid
import zipfile
import zlib
from pathlib import Path

from songelier.settings import Settings
from songelier.storage.audio_files import COMPILATIONS, TrackMetadata
from songelier.storage.transcode_cache import TranscodeCache

UNKNOWN_ARTIST = "Unknown Artist"
UNKNOWN_ALBUM = "Unknown Album"
_UNSAFE = re.compile(r'[/\\:*?"<>|\x00-\x1f]')
MAX_NAME_LENGTH = 120
# Linux allows 255 bytes, and a Chinese letter takes three. This leaves room
# for the extension and a number.
MAX_NAME_BYTES = 230
MAX_EXTENSION = 10
# Files that operating systems leave behind; dropped without a mention.
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}
MAX_ZIP_FILES = 10_000
# Uploads stop before the disk is full: the database, the transcode cache and
# the rest of the server need room too.
KEEP_FREE = 1_000_000_000


def has_room(folder: Path, needed: int = 0) -> bool:
    """Whether the folder's disk can take this many bytes more and still have
    some free."""
    return shutil.disk_usage(folder).free - needed >= KEEP_FREE


class UnpackError(Exception):
    """A zip that wasn't unpacked; the message says why, to the Member."""


def unpack_zip(archive: Path, target: Path, max_bytes: int) -> int:
    """Unpack a zip into a folder; how many bytes that took. What comes out is
    counted on the way, as a small zip can hold far more than it says.

    Raises UnpackError for a zip that can't be read, or that is too much: then
    nothing of it is left."""
    unpacked = 0
    target.mkdir(parents=True)
    try:
        with zipfile.ZipFile(archive) as opened:
            entries = [e for e in opened.infolist() if not e.is_dir()]
            if len(entries) > MAX_ZIP_FILES:
                raise UnpackError("This zip holds too many files.")
            for entry in entries:
                # Names can't reach outside the folder.
                parts = [p for p in entry.filename.split("/") if p not in _NOWHERE]
                if not parts or "__MACOSX" in parts:
                    continue
                path = target.joinpath(*parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                with opened.open(entry) as packed, path.open("wb") as out:
                    while chunk := packed.read(1024 * 1024):
                        unpacked += len(chunk)
                        if unpacked > max_bytes:
                            raise UnpackError("This zip is too big when unpacked.")
                        if not has_room(target, len(chunk)):
                            raise UnpackError(
                                "The server has too little disk space left to"
                                " unpack this zip."
                            )
                        out.write(chunk)
    except UnpackError:
        shutil.rmtree(target)
        raise
    # RuntimeError: encrypted, or packed in a way Python doesn't know.
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError) as error:
        shutil.rmtree(target)
        raise UnpackError("Couldn't open this zip file.") from error
    return unpacked


# Parts of a name in a zip that lead nowhere, or out of the folder.
_NOWHERE = ("", ".", "..")


def safe_name(name: str) -> str:
    """A file or folder name that is safe on every file system."""
    name = _UNSAFE.sub("_", name).strip().lstrip(".")[:MAX_NAME_LENGTH]
    name = name.encode(errors="ignore")[:MAX_NAME_BYTES].decode(errors="ignore")
    return name.rstrip(". ") or "_"


def safe_file_name(name: str) -> str:
    """A safe name for an uploaded file, with the extension it came with
    however long it is: that tells what the file is."""
    path = Path(name)
    return safe_name(path.stem) + _UNSAFE.sub("_", path.suffix[:MAX_EXTENSION])


def canonical_path(metadata: TrackMetadata, fallback_title: str, suffix: str) -> Path:
    """Where a Track belongs in the music folder, by album artist and Album:
    ``Album Artist/Album/1-02 Title.ext``, with a disc prefix only on
    multi-disc Albums and Compilations under ``Compilations``."""
    if metadata.compilation:
        top = COMPILATIONS
    else:
        top = metadata.album_artist or metadata.artist or UNKNOWN_ARTIST
    number = ""
    if metadata.track_number:
        number = f"{metadata.track_number:02d} "
        disc = metadata.disc_number or 1  # as the song lists group them
        if (metadata.disc_count or 1) > 1 or disc > 1:
            number = f"{disc}-{number}"
    file_name = safe_name(number + (metadata.title or fallback_title))
    return (
        Path(safe_name(top))
        / safe_name(metadata.album or UNKNOWN_ALBUM)
        / (file_name + suffix.lower())
    )


class Storage:
    """Files in the Inbox folder and the music folder, for one installation, and
    the transcode cache that goes with them."""

    def __init__(self, settings: Settings) -> None:
        self.music_root = settings.music_root
        self.inbox_dir = settings.inbox_dir
        self.max_import_bytes = settings.max_import_bytes
        # Another program's, which is only read (ADR-0012).
        self.watched_folder = settings.watched_folder
        self.transcode_cache = TranscodeCache(settings)

    def inbox_file(self, relative: str) -> Path:
        return self.inbox_dir / relative

    def music_file(self, relative: str) -> Path:
        return self.music_root / relative

    def move_to_inbox(self, member_id: int, source: Path) -> str:
        """Move a staged file into the Member's part of the Inbox folder."""
        relative = self.inbox_path(member_id, uuid.uuid4().hex + source.suffix.lower())
        self._move(source, self.inbox_file(relative))
        return relative

    def inbox_path(self, member_id: int, file: str) -> str:
        """Where a file of this name is in the Member's part of the Inbox folder."""
        return f"{member_id}/{Path(file).name}"

    def move_within_inbox(self, relative: str, target: str) -> None:
        """Move a file that waited in the Inbox folder. Once it has moved, doing
        it again changes nothing."""
        source, destination = self.inbox_file(relative), self.inbox_file(target)
        if source.exists() or not destination.exists():
            self._move(source, destination)

    def staging(self, name: str) -> Path:
        """A folder where uploads wait for their Import job to run."""
        return self.inbox_dir / ".staging" / name

    def discard_from_inbox(self, relative: str) -> None:
        self.inbox_file(relative).unlink(missing_ok=True)

    # Only jobs move files into and within the music folder, and they run one
    # at a time. So a name found free here is still free when the file moves.

    def new_path(
        self, inbox_relative: str, metadata: TrackMetadata, fallback_title: str
    ) -> str:
        """Where an Inbox file goes in the music folder: its canonical path,
        or with a number if that is taken ("01 Title 2.mp3")."""
        suffix = Path(inbox_relative).suffix
        return self._free_path(canonical_path(metadata, fallback_title, suffix))

    def move_to_music_folder(self, inbox_relative: str, target: str) -> None:
        """File an Inbox file at its new path. After a restart it finishes a
        move: one that was done, or a copy to another disk cut off halfway."""
        source, destination = self.inbox_file(inbox_relative), self.music_file(target)
        if destination.exists() and not source.exists():
            return
        try:
            self._move(source, destination)
        except OSError:
            if source.exists():  # leave no half a song behind
                self.delete_from_music_folder(target)
            raise

    def path_for(
        self, relative: str, metadata: TrackMetadata, fallback_title: str
    ) -> str:
        """Where a file in the music folder belongs now: where it is, if that
        is still its canonical path, otherwise a free name there."""
        source = self.music_file(relative)
        wanted = canonical_path(metadata, fallback_title, source.suffix)
        if wanted.as_posix() == relative:
            return relative
        return self._free_path(wanted, source)

    def move_in_music_folder(self, relative: str, new_relative: str) -> None:
        """Move a file within the music folder, then remove the folders it
        leaves empty, so no empty Album or artist folders stay behind."""
        source = self.music_file(relative)
        self._move(source, self.music_file(new_relative))
        self._remove_empty_folders(source.parent)

    def replacement_path(
        self, relative: str, metadata: TrackMetadata, fallback_title: str, suffix: str
    ) -> str:
        """Where a new file for a song in the music folder goes: where the old
        one is, if that is still its canonical path, otherwise a free name."""
        wanted = canonical_path(metadata, fallback_title, suffix)
        if wanted.as_posix() == relative:
            return relative
        return self._free_path(wanted, self.music_file(relative))

    def put_in_music_folder(self, source: Path, target: str) -> None:
        """Move a file into the music folder, in place of any file there. That
        one is only replaced once the new one is all there."""
        destination = self.music_file(target)
        partial = destination.with_name(destination.name + ".new")
        self._move(source, partial)
        partial.replace(destination)

    def _free_path(self, wanted: Path, moving: Path | None = None) -> str:
        """The wanted path in the music folder, or "name 2.ext" and so on if
        another file has it. The file being moved doesn't count: on a disk
        that ignores case, "01 rent.mp3" is already "01 Rent.mp3"."""
        candidate, n = wanted, 1
        while True:
            existing = self.music_file(str(candidate))
            if not existing.exists():
                break
            if moving is not None and existing.samefile(moving):
                break
            n += 1
            candidate = wanted.with_name(f"{wanted.stem} {n}{wanted.suffix}")
        return candidate.as_posix()

    def _move(self, source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(source, target)

    def delete_from_music_folder(self, relative: str) -> None:
        """Delete a file from the music folder, and the folders it leaves empty."""
        path = self.music_file(relative)
        path.unlink(missing_ok=True)
        self._remove_empty_folders(path.parent)

    def _remove_empty_folders(self, folder: Path) -> None:
        """Remove the folder and its parents up to the music folder while
        they hold nothing but files operating systems leave behind."""
        root = self.music_root.resolve()
        while folder.is_dir() and folder.resolve() != root:
            leftovers = list(folder.iterdir())
            if any(
                f.name not in JUNK and not f.name.startswith("._") for f in leftovers
            ):
                return
            for leftover in leftovers:
                leftover.unlink()
            folder.rmdir()
            folder = folder.parent
