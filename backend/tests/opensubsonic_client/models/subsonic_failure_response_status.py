from enum import StrEnum


class SubsonicFailureResponseStatus(StrEnum):
    FAILED = "failed"

    def __str__(self) -> str:
        return str(self.value)
