"""What is inside audio files: their tags and pictures, read and written in the way
each format keeps them. Where the files go is in `storage.py`.
"""

import base64
import errno
import re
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

SUPPORTED_FORMATS = (MP3, MP4, FLAC, OggVorbis, OggOpus)
COMPILATIONS = "Compilations"
# By file name, because the browser needs the container type.
AUDIO_TYPES = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/ogg",
}
# File types an Import recognises. Audio it can't read is reported; anything
# that is neither audio nor a cover image (PDFs, cue sheets) is ignored.
READABLE_AUDIO = set(AUDIO_TYPES)
OTHER_AUDIO = {".aac", ".wav", ".aif", ".aiff", ".wma", ".ape", ".alac", ".m4p", ".mka"}
LOSSLESS = {"alac", "flac"}  # as TrackMetadata.codec
IMAGES = {".jpg", ".jpeg", ".png"}
COVER_NAMES = {"cover", "folder", "front", "album", "artwork"}
# FLAC files can't hold a picture larger than 16 MB.
MAX_IMAGE_BYTES = 16_000_000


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
