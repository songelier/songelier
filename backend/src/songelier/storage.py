"""Storage: where files go in the music folder and the Inbox folder, and what
is in them: tags, artwork and zips.

The music folder is laid out by album artist and Album, a clean, correctly tagged
library at all times (ADR-0002, ADR-0003). Files wait in the Inbox folder,
outside it, until they are added to the Collection (ADR-0005).
"""

import base64
import errno
import os
import re
import shutil
import time
import uuid
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mutagen
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

from songelier.ffmpeg import Conversions
from songelier.settings import Settings

SUPPORTED_FORMATS = (MP3, MP4, FLAC, OggVorbis, OggOpus)
UNKNOWN_ARTIST = "Unknown Artist"
UNKNOWN_ALBUM = "Unknown Album"
COMPILATIONS = "Compilations"
_UNSAFE = re.compile(r'[/\\:*?"<>|\x00-\x1f]')
MAX_NAME_LENGTH = 120
# Linux allows 255 bytes, and a Chinese letter takes three. This leaves room
# for the extension and a number.
MAX_NAME_BYTES = 230
MAX_EXTENSION = 10
# File types an Import recognises. Audio it can't read is reported; anything
# that is neither audio nor a cover image (PDFs, cue sheets) is ignored.
READABLE_AUDIO = {".mp3", ".m4a", ".mp4", ".flac", ".ogg", ".oga", ".opus"}
OTHER_AUDIO = {".aac", ".wav", ".aif", ".aiff", ".wma", ".ape", ".alac", ".m4p", ".mka"}
LOSSLESS = {"alac", "flac"}  # as TrackMetadata.codec
IMAGES = {".jpg", ".jpeg", ".png"}
COVER_NAMES = {"cover", "folder", "front", "album", "artwork"}
# Files that operating systems leave behind; dropped without a mention.
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}
# FLAC files can't hold a picture larger than 16 MB.
MAX_IMAGE_BYTES = 16_000_000
MAX_ZIP_FILES = 10_000
# Uploads stop before the disk is full: the database, the transcode cache and
# the rest of the server need room too.
KEEP_FREE = 1_000_000_000


@dataclass(frozen=True)
class TrackMetadata:
    """What an audio file's tags and stream say about it."""

    title: str = ""
    artist: str = ""
    album: str = ""
    album_artist: str = ""
    genre: str = ""
    year: int | None = None
    track_number: int | None = None
    track_count: int | None = None
    disc_number: int | None = None
    disc_count: int | None = None
    compilation: bool = False
    has_artwork: bool = False
    seconds: float = 0.0
    codec: str = ""

    @property
    def grouping_artist(self) -> str:
        """Whose Album this is: the album artist, else the artist."""
        if self.album_artist:
            return self.album_artist
        return COMPILATIONS if self.compilation else self.artist

    @property
    def album_key(self) -> str:
        """Album title and album artist, ignoring case and surrounding space."""
        album = self.album.strip().lower()
        return f"{album}\x1f{self.grouping_artist.strip().lower()}"


def _number_pair(value: str) -> tuple[int | None, int | None]:
    """'3/12' -> (3, 12); '3' -> (3, None); '0/2' -> (None, 2). Anything that
    isn't a sensible number is left out; "①" is a digit to Python."""
    parts = [p.strip() for p in value.split("/", 1)]
    numbers = [
        int(p) if p.isdecimal() and len(p) < 5 and int(p) else None for p in parts
    ]
    return numbers[0], numbers[1] if len(numbers) > 1 else None


def disk_error(error: BaseException | None) -> OSError | None:
    """The trouble with the disk behind an error, such as a full one or a NAS
    that is away. mutagen reports that in the same way as a damaged file."""
    while error is not None:
        # Looking for something before the start of a file is an OSError too, but
        # that is the file's own fault.
        if isinstance(error, OSError) and error.errno not in (None, errno.EINVAL):
            return error
        error = error.__cause__ or error.__context__
    return None


def read_metadata(path: Path) -> TrackMetadata | None:
    """Read tags and duration; None when it isn't supported audio. Raises an
    OSError when the disk is in trouble."""
    try:
        audio = mutagen.File(path)
        easy = mutagen.File(path, easy=True)
    except mutagen.MutagenError as error:
        if trouble := disk_error(error):
            raise trouble from error
        return None
    if not isinstance(audio, SUPPORTED_FORMATS) or easy is None:
        return None

    tags = easy.tags or {}

    def text(key: str) -> str:
        values = tags.get(key) or [""]
        return str(values[0]).strip()

    track_number, track_count = _number_pair(text("tracknumber"))
    disc_number, disc_count = _number_pair(text("discnumber"))
    # Vorbis comments (FLAC, Ogg) keep the totals in tags of their own.
    track_count = track_count or _number_pair(text("tracktotal"))[0]
    track_count = track_count or _number_pair(text("totaltracks"))[0]
    disc_count = disc_count or _number_pair(text("disctotal"))[0]
    disc_count = disc_count or _number_pair(text("totaldiscs"))[0]
    year = re.match(r"\d{4}", text("date"))
    # Format-specific tags: MP4 atoms, ID3 frames or Vorbis comments.
    raw: Any = audio.tags
    if isinstance(audio, MP4):
        compilation = bool(raw and raw.get("cpil"))
        codec = "alac" if audio.info.codec == "alac" else "aac"
    else:
        compilation = text("compilation").lower() in ("1", "true", "yes")
        if isinstance(audio, MP3):
            codec = "mp3"
        elif isinstance(audio, FLAC):
            codec = "flac"
        else:
            codec = "opus" if isinstance(audio, OggOpus) else "vorbis"

    return TrackMetadata(
        title=text("title"),
        artist=text("artist"),
        album=text("album"),
        # Some programs write it with a space in FLAC and Ogg files.
        album_artist=text("albumartist") or text("album artist"),
        genre=text("genre"),
        year=(int(year.group()) or None) if year else None,
        track_number=track_number,
        track_count=track_count,
        disc_number=disc_number,
        disc_count=disc_count,
        compilation=compilation,
        has_artwork=_picture(audio) is not None,
        seconds=float(audio.info.length) if audio.info else 0.0,
        codec=codec,
    )


def image_type(data: bytes) -> str | None:
    """The media type of a JPEG or PNG image, by its first bytes."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def _embedded(audio: Any) -> Iterator[bytes]:
    """What the file's tags hold as pictures, which may be anything."""
    raw = audio.tags
    if isinstance(audio, MP4):
        yield from (bytes(cover) for cover in (raw and raw.get("covr")) or [])
    elif isinstance(audio, MP3):
        yield from (frame.data for frame in (raw.getall("APIC") if raw else []))
    elif isinstance(audio, FLAC):
        yield from (picture.data for picture in audio.pictures)
    else:
        for block in (raw and raw.get("metadata_block_picture")) or []:
            try:
                yield Picture(base64.b64decode(block)).data
            except ValueError, mutagen.MutagenError:
                continue  # garbled


def _picture(audio: Any) -> tuple[bytes, str] | None:
    """The first embedded JPEG or PNG and its media type, or None. Told by the
    picture itself: the type in the tags can claim anything, such as HTML,
    which a browser would run as a page of this app."""
    for data in _embedded(audio):
        if mime := image_type(data):
            return data, mime
    return None


def read_artwork(path: Path) -> tuple[bytes, str] | None:
    """The file's embedded picture and its media type, or None."""
    try:
        audio = mutagen.File(path)
    except mutagen.MutagenError:
        return None
    return None if audio is None else _picture(audio)


# The metadata a Member can edit, and the "easy" tag names of the text ones.
EDITABLE = frozenset(
    {
        "title",
        "artist",
        "album",
        "album_artist",
        "genre",
        "year",
        "track_number",
        "track_count",
        "disc_number",
        "disc_count",
        "compilation",
    }
)
_TEXT_TAGS = {
    "title": "title",
    "artist": "artist",
    "album": "album",
    "album_artist": "albumartist",
    "genre": "genre",
}


def write_tags(path: Path, metadata: TrackMetadata, fields: set[str]) -> None:
    """Write some fields of the metadata into the file's own tags, in the
    way each format keeps them. Only these fields are touched, so a full date
    stays as it is unless the year is edited. An empty value removes the tag.
    """
    easy: Any = mutagen.File(path, easy=True)
    tags = _tags_of(easy)
    vorbis = isinstance(easy, FLAC | OggVorbis | OggOpus)

    def drop(key: str) -> None:
        if key in tags:  # FLAC's tags are a list underneath: no pop(key)
            del tags[key]

    def put(key: str, value: object) -> None:
        if value in ("", None, 0):
            drop(key)
        else:
            tags[key] = [str(value)]

    for field, key in _TEXT_TAGS.items():
        if field in fields:
            put(key, getattr(metadata, field))
    if vorbis and "album_artist" in fields:
        drop("album artist")
    if "year" in fields:
        put("date", metadata.year)
    for kind in ("track", "disc"):
        if not fields & {f"{kind}_number", f"{kind}_count"}:
            continue
        number = getattr(metadata, f"{kind}_number")
        count = getattr(metadata, f"{kind}_count")
        if vorbis:
            put(f"{kind}number", number)
            put(f"{kind}total", count)
            drop(f"total{kind}s")
        else:  # ID3 and MP4 keep "3/12" together; "0/2" is a count alone
            put(f"{kind}number", f"{number or 0}/{count}" if count else number)
    if "compilation" in fields and not isinstance(easy, MP4):
        put("compilation", 1 if metadata.compilation else None)
    easy.save()
    if "compilation" in fields and isinstance(easy, MP4):
        raw: Any = mutagen.File(path)
        if metadata.compilation:
            raw.tags["cpil"] = True
        else:
            raw.tags.pop("cpil", None)
        raw.save()


def _tags_of(audio: Any) -> Any:
    """The file's tags, adding an empty set first if it has none."""
    if audio.tags is None:
        audio.add_tags()
    return audio.tags


def embed_artwork(path: Path, data: bytes, mime: str) -> None:
    """Make an image the file's front cover, in the format's own tag."""
    audio: Any = mutagen.File(path)
    tags = _tags_of(audio)
    if isinstance(audio, MP4):
        kind = MP4Cover.FORMAT_PNG if mime == "image/png" else MP4Cover.FORMAT_JPEG
        tags["covr"] = [MP4Cover(data, imageformat=kind)]
    elif isinstance(audio, MP3):
        tags.delall("APIC")
        tags.add(APIC(encoding=3, mime=mime, type=3, desc="", data=data))
    else:
        picture = Picture()
        picture.type, picture.mime, picture.data = 3, mime, data
        if isinstance(audio, FLAC):
            audio.clear_pictures()
            audio.add_picture(picture)
        else:
            block = base64.b64encode(picture.write()).decode("ascii")
            tags["metadata_block_picture"] = [block]
    audio.save()


def cover_likeliness(name: str, size: int) -> tuple[bool, int]:
    """For sorting the pictures in a folder by how likely they are the cover:
    one named like a cover (cover.jpg, folder.png), otherwise the largest."""
    return Path(name).stem.lower() in COVER_NAMES, size


def pick_cover(images: list[Path]) -> tuple[bytes, str] | None:
    """The picture in a folder most likely to be the cover, and its media
    type. Files that aren't really pictures, or too big ones, are passed over."""

    def likeliest(image: Path) -> tuple[bool, int]:
        return cover_likeliness(image.name, image.stat().st_size)

    for image in sorted(images, key=likeliest, reverse=True):
        if image.stat().st_size > MAX_IMAGE_BYTES:
            continue
        data = image.read_bytes()
        if mime := image_type(data):
            return data, mime
    return None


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


# The formats phone apps may ask for a smaller copy in, named as Track.codec
# names the codec: ffmpeg's encoder, container and the file extension.
CONVERSIONS = {
    "mp3": ("libmp3lame", "mp3", "mp3"),
    "aac": ("aac", "ipod", "m4a"),
    "opus": ("libopus", "ogg", "opus"),
}


class Storage:
    """Files in the Inbox folder and the music folder, for one installation."""

    def __init__(self, settings: Settings) -> None:
        self.music_root = settings.music_root
        self.inbox_dir = settings.inbox_dir
        self.transcode_cache = settings.transcode_cache
        self.max_import_bytes = settings.max_import_bytes
        self._conversions = Conversions()

    def flac_version(self, track_id: int, relative: str) -> Path:
        """A FLAC copy of an Apple Lossless file, which most browsers can't
        play. Made with ffmpeg on first use and kept in the transcode cache.

        Raises TranscodeError when ffmpeg can't convert the file."""
        target = self.transcode_cache / "flac" / f"{track_id}.flac"
        return self._converted(relative, "alac", target, ["-c:a", "flac"])

    def smaller_version(
        self, track_id: int, relative: str, codec: str, format: str, kbps: int
    ) -> Path:
        """A copy of a Track at a lower bitrate or in another format, for a
        phone on mobile data (`CONVERSIONS`). Made with ffmpeg on first use
        and kept in the transcode cache, one folder per format and bitrate.

        Raises TranscodeError when ffmpeg can't convert the file."""
        encoder, muxer, extension = CONVERSIONS[format]
        target = self.transcode_cache / f"{format}-{kbps}" / f"{track_id}.{extension}"
        options = ["-c:a", encoder, "-b:a", f"{kbps}k", "-f", muxer]
        if muxer == "ipod":  # MP4: the index first, so playing starts at once
            options[-2:-2] = ["-movflags", "+faststart"]
        return self._converted(relative, codec, target, options)

    def _converted(
        self, relative: str, codec: str, target: Path, options: list[str]
    ) -> Path:
        """The cached conversion of a music file, made with ffmpeg's options
        if it isn't there yet. The cache has one folder per output format, a
        file per Track named by its id, and can be wiped at any time."""
        if target.exists():
            # Its access time records when it was last used, for the
            # housekeeping's size cap; set here, as the NAS may not.
            os.utime(target, ns=(time.time_ns(), target.stat().st_mtime_ns))
        else:
            self._conversions.make(self.music_file(relative), codec, target, options)
        return target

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

    def forget_conversions(self, track_id: int) -> None:
        """Delete a Track's copies in the transcode cache, in every format."""
        for copy in self.transcode_cache.glob(f"*/{track_id}.*"):
            copy.unlink(missing_ok=True)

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
