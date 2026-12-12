from enum import StrEnum


class ExplicitStatus(StrEnum):
    CLEAN = "clean"
    EXPLICIT = "explicit"
    VALUE_2 = ""

    def __str__(self) -> str:
        return str(self.value)
