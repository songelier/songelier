from enum import StrEnum


class SubsonicSuccessResponseStatus(StrEnum):
    OK = "ok"

    def __str__(self) -> str:
        return str(self.value)
