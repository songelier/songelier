"""Makes the songs both sides read in their tests: the server
(storage/audio_files.py) and the page that scans a folder
(frontend/src/migrate/songTags.ts). They must agree on what a song says, as the
page decides what a Migration will do.

    uv run python tests/make_tag_samples.py

The songs are a moment of silence each, kept in one JSON file with what the
server reads from them: the repository holds no audio files. Look at the
changes before committing them.
"""

import dataclasses
import json
import subprocess
import tempfile
from base64 import b64decode, b64encode
from collections.abc import Callable
from pathlib import Path

import mutagen.id3 as id3
from mutagen.apev2 import APEv2
from mutagen.flac import FLAC, Picture
from mutagen.id3 import ID3
from mutagen.mp4 import MP4, MP4Cover, MP4FreeForm
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

from songelier.storage.audio_files import read_metadata

SAMPLES = Path(__file__).parents[2] / "frontend/src/migrate/__tests__/songs.json"
# Where they are made.
folder = Path()
# A 1x1 PNG, and the start of a JPEG.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c63606060f80f00010401005fe5c34b0000000049454e44ae426082"
)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64

# ffmpeg's own Vorbis encoder is always there, but only takes stereo.
VORBIS = ["-c:a", "vorbis", "-strict", "-2", "-ac", "2"]
CODECS = {
    "mp3": ["-c:a", "libmp3lame", "-id3v2_version", "0", "-write_id3v1", "0"],
    "m4a": ["-c:a", "aac"],
    "mp4": ["-c:a", "aac"],
    "alac": ["-c:a", "alac"],
    "flac": ["-c:a", "flac"],
    "ogg": VORBIS,
    "oga": VORBIS,
    "opus": ["-c:a", "libopus"],
}


def silence(name: str, codec: str) -> Path:
    path = folder / name
    source = "anullsrc=r=48000:cl=mono"
    subprocess.run(
        [
            *("ffmpeg", "-hide_banner", "-loglevel", "error", "-y"),
            *("-f", "lavfi", "-i", source, "-t", "0.2", "-map_metadata", "-1"),
            *("-fflags", "+bitexact", "-flags:a", "+bitexact"),
            *(*CODECS[codec], str(path)),
        ],
        check=True,
    )
    return path


def picture(data: bytes, mime: str) -> Picture:
    made = Picture()
    made.data, made.mime, made.type = data, mime, 3
    return made


def mp3(
    name: str, *frames: id3.Frame, version: int = 4, old: dict[str, str] | None = None
) -> None:
    """With an ID3v2 tag of this version, and possibly an old ID3v1 one."""
    path = silence(name, "mp3")
    if frames:
        tags = ID3()
        for frame in frames:
            tags.add(frame)
        if version == 3:
            tags.update_to_v23()
        tags.save(path, v1=0, v2_version=version)
    if old:
        add_id3v1(path, old)


def add_id3v1(path: Path, tags: dict[str, str]) -> None:
    """The oldest kind of tag: the file's last 128 bytes."""

    def field(key: str, size: int) -> bytes:
        return tags.get(key, "").encode("latin-1")[:size].ljust(size, b"\0")

    with path.open("ab") as file:
        file.write(
            b"TAG"
            + b"".join(field(k, 30) for k in ("title", "artist", "album"))
            + field("year", 4)
            + field("comment", 28)
            + bytes([0, int(tags.get("track", 0)), 17])  # Rock
        )


def mp4(name: str, codec: str, tags: dict[str, object]) -> None:
    audio = MP4(silence(name, codec))
    audio.delete()
    for key, value in tags.items():
        audio[key] = value
    audio.save()


def vorbis(
    name: str,
    kind: Callable[[Path], FLAC | OggVorbis | OggOpus],
    tags: dict[str, list[str]],
    cover: bytes | None = None,
) -> None:
    audio = kind(silence(name, name.rsplit(".")[-1]))
    audio.delete()
    for key, value in tags.items():
        audio[key] = value
    if cover and isinstance(audio, FLAC):
        audio.add_picture(picture(cover, "image/png"))
    elif cover:
        block = picture(cover, "image/png").write()
        audio["metadata_block_picture"] = [b64encode(block).decode("ascii")]
    audio.save()


def make() -> None:
    utf8, utf16, latin = 3, 1, 0
    # MP3
    mp3(
        "id3v24.mp3",
        id3.TIT2(encoding=utf8, text="Æble på øen"),
        id3.TPE1(encoding=utf8, text="Søren & Åse"),
        id3.TALB(encoding=utf8, text="Blåbærgrød"),
        id3.TPE2(encoding=utf8, text="Diverse"),
        id3.TCON(encoding=utf8, text="Pop"),
        id3.TDRC(encoding=utf8, text="1998-05-02"),
        id3.TRCK(encoding=utf8, text="07/12"),
        id3.TPOS(encoding=utf8, text="2/2"),
        id3.TCMP(encoding=utf8, text="1"),
        id3.APIC(encoding=utf8, mime="image/png", type=3, desc="", data=PNG),
    )
    mp3(
        "id3v23.mp3",
        id3.TIT2(encoding=utf16, text="Æblet"),
        id3.TPE1(encoding=utf16, text="Ærenprisen"),
        id3.TALB(encoding=latin, text="Album \x96"),
        id3.TCON(encoding=latin, text="(17)"),
        id3.TDRC(encoding=latin, text="1978"),
        id3.TRCK(encoding=latin, text="3"),
        id3.APIC(encoding=latin, mime="image/jpg", type=0, desc="x", data=JPEG),
        version=3,
    )
    mp3(
        "several-values.mp3",
        id3.TIT2(encoding=utf8, text=["One", "Two"]),
        id3.TPE1(encoding=utf8, text=["First", "Second"]),
        id3.TPE2(encoding=utf8, text=["Both", "Again"]),
        id3.TALB(encoding=utf8, text="AC/DC Live"),
        id3.TCON(encoding=utf8, text=["Rock", "Pop"]),
        id3.TCMP(encoding=utf8, text="0"),
        # Not a picture, whatever it says.
        id3.APIC(encoding=utf8, mime="image/png", type=3, desc="", data=b"none"),
    )
    mp3(
        "odd-values.mp3",
        id3.TIT2(encoding=utf8, text="  Spaces around  "),
        id3.TPE1(encoding=utf8, text="One / Other"),
        # Not 255, "no genre": mutagen calls that "Unknown", the page drops it.
        id3.TCON(encoding=utf8, text="13"),
        id3.TRCK(encoding=utf8, text="0/0"),
        id3.TPOS(encoding=utf8, text="A"),
        id3.TDRC(encoding=utf8, text="0000"),
    )
    mp3(
        "only-id3v1.mp3",
        old={
            "title": "Old Song",
            "artist": "Old Artist",
            "album": "Old Album",
            "year": "1971",
            "track": "4",
        },
    )
    mp3(
        "id3v1-and-v2.mp3",
        id3.TIT2(encoding=utf8, text="A title that is longer than the old thirty"),
        id3.TPE1(encoding=utf8, text="New Artist"),
        old={
            "title": "A title that is longer than th",
            "artist": "Old Artist",
            "album": "Old Album",
            "year": "1971",
            "track": "4",
        },
    )
    mp3(
        "ape-and-id3.mp3",
        id3.TIT2(encoding=utf8, text="Blå himmel"),
        id3.TRCK(encoding=utf8, text="9/20"),
    )
    ape = APEv2()
    ape["Title"] = "Bl? himmel"
    ape["Album Artist"] = "VA"
    ape.save(folder / "ape-and-id3.mp3")
    # It comes before the oldest one, which is always last.
    add_id3v1(folder / "ape-and-id3.mp3", {"title": "Bla", "album": "Old Album"})
    # An MP3 with a WAVE file around it, its tags in front.
    mp3("in-wave.mp3")
    inside = folder / "in-wave.mp3"
    subprocess.run(
        [
            *("ffmpeg", "-hide_banner", "-loglevel", "error", "-y"),
            *("-i", str(inside), "-c", "copy", "-f", "wav", f"{inside}.wav"),
        ],
        check=True,
    )
    Path(f"{inside}.wav").replace(inside)
    tags = ID3()
    tags.add(id3.TIT2(encoding=utf8, text="Wrapped"))
    tags.save(inside, v1=0)
    mp3("no-tags.mp3")
    # AAC and Apple Lossless
    full: dict[str, object] = {
        "\xa9nam": ["Walk of Life"],
        "\xa9ART": ["Dire Straits"],
        "\xa9alb": ["Brothers in Arms"],
        "aART": ["Dire Straits & venner"],
        "\xa9gen": ["Rock"],
        "\xa9day": ["1985-05-13T07:00:00Z"],
        "trkn": [(3, 9)],
        "disk": [(1, 2)],
        "cpil": True,
        "covr": [MP4Cover(PNG, imageformat=MP4Cover.FORMAT_PNG)],
        "----:com.apple.iTunes:iTunNORM": [MP4FreeForm(b" 00000A")],
    }
    mp4("aac.m4a", "m4a", full)
    mp4("alac.m4a", "alac", full | {"cpil": False})
    mp4("aac.mp4", "mp4", {"\xa9nam": ["No totals"], "trkn": [(5, 0)]})
    mp4(
        "odd-values.m4a",
        "m4a",
        {
            "\xa9nam": [" One "],
            "\xa9ART": ["First", "Second"],
            "\xa9day": ["May 1985"],
            "trkn": [(0, 12)],
            "covr": [MP4Cover(b"none", imageformat=MP4Cover.FORMAT_JPEG)],
        },
    )
    mp4("no-tags.m4a", "m4a", {})
    # FLAC, Ogg Vorbis and Opus
    comments = {
        "title": ["Så længe"],
        "artist": ["First", "Second"],
        "album": ["Blåbærgrød"],
        "albumartist": ["Diverse"],
        "genre": ["Rock", "Pop"],
        "date": ["1998-05-02"],
        "compilation": ["1"],
    }
    numbers = {"tracknumber": ["07/12"], "discnumber": ["1/2"]}
    totals = {
        "tracknumber": ["7"],
        "tracktotal": ["12"],
        "discnumber": ["1"],
        "disctotal": ["2"],
    }
    other_totals = {
        "tracknumber": ["7"],
        "totaltracks": ["12"],
        "discnumber": ["1"],
        "totaldiscs": ["2"],
    }
    vorbis("flac.flac", FLAC, comments | numbers, PNG)
    vorbis("vorbis.ogg", OggVorbis, comments | totals, PNG)
    vorbis("vorbis.oga", OggVorbis, comments | other_totals)
    vorbis("opus.opus", OggOpus, comments | totals, JPEG)
    vorbis(
        "odd-values.flac",
        FLAC,
        {
            "title": ["  Spaces  "],
            "album artist": ["With a space"],
            "year": ["1999"],
            "tracknumber": ["A1"],
            "compilation": ["0"],
        },
        b"none",
    )
    vorbis("no-tags.flac", FLAC, {})
    vorbis("no-tags.opus", OggOpus, {})
    # Not songs, whatever they are called.
    (folder / "text.mp3").write_bytes(b"This is not a song.\n" * 20)
    (folder / "text.m4a").write_bytes(b"This is not a song.\n" * 20)
    (folder / "empty.flac").write_bytes(b"")


def server_reads(path: Path) -> dict | None:
    metadata = read_metadata(path)
    return dataclasses.asdict(metadata) if metadata else None


def check(samples: dict[str, dict], at: Path) -> dict[str, dict | None]:
    """What the server reads from the samples now, written out in a folder."""
    for name, sample in samples.items():
        (at / name).write_bytes(b64decode(sample["file"]))
    return {name: server_reads(at / name) for name in samples}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        make()
        samples = {
            path.name: {
                "file": b64encode(path.read_bytes()).decode("ascii"),
                "server": server_reads(path),
            }
            for path in sorted(folder.iterdir())
        }
    SAMPLES.write_text(json.dumps(samples, indent=2, ensure_ascii=False) + "\n")
