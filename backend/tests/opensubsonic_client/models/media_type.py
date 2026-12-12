from enum import StrEnum


class MediaType(StrEnum):
    ALBUM = "album"
    ARTIST = "artist"
    SONG = "song"

    def __str__(self) -> str:
        return str(self.value)
