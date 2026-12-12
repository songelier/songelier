from enum import StrEnum


class GenericMediaType(StrEnum):
    AUDIOBOOK = "audiobook"
    MUSIC = "music"
    PODCAST = "podcast"
    VIDEO = "video"

    def __str__(self) -> str:
        return str(self.value)
