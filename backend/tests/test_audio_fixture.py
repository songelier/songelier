"""The audio generator later tests rely on produces real, tagged files."""

import mutagen
import pytest
from conftest import AudioFactory
from mutagen.mp4 import MP4


@pytest.mark.parametrize("fmt", ["mp3", "aac", "alac", "flac"])
def test_generates_tagged_audio(make_audio: AudioFactory, fmt: str) -> None:
    path = make_audio(fmt, title="Money for Nothing", artist="Dire Straits")

    audio = mutagen.File(path, easy=True)
    assert audio is not None
    assert audio["title"] == ["Money for Nothing"]
    assert audio["artist"] == ["Dire Straits"]
    assert 0.5 < audio.info.length < 1.5


def test_alac_and_aac_share_an_extension_but_not_a_codec(
    make_audio: AudioFactory,
) -> None:
    alac, aac = make_audio("alac"), make_audio("aac")

    assert alac.suffix == aac.suffix == ".m4a"
    assert MP4(alac).info.codec == "alac"
    aac_codec = MP4(aac).info.codec
    assert aac_codec is not None
    assert aac_codec.startswith("mp4a")
