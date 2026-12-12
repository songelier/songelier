from enum import IntEnum


class SubsonicErrorCode(IntEnum):
    VALUE_0 = 0
    VALUE_10 = 10
    VALUE_20 = 20
    VALUE_30 = 30
    VALUE_40 = 40
    VALUE_41 = 41
    VALUE_42 = 42
    VALUE_43 = 43
    VALUE_44 = 44
    VALUE_50 = 50
    VALUE_60 = 60
    VALUE_70 = 70

    def __str__(self) -> str:
        return str(self.value)
