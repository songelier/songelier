from enum import StrEnum


class AlbumListType(StrEnum):
    ALPHABETICALBYARTIST = "alphabeticalByArtist"
    ALPHABETICALBYNAME = "alphabeticalByName"
    BYGENRE = "byGenre"
    BYYEAR = "byYear"
    FREQUENT = "frequent"
    HIGHEST = "highest"
    NEWEST = "newest"
    RANDOM = "random"
    RECENT = "recent"
    STARRED = "starred"

    def __str__(self) -> str:
        return str(self.value)
