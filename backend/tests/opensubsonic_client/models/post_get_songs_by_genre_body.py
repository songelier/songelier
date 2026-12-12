from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostGetSongsByGenreBody")


@_attrs_define
class PostGetSongsByGenreBody:
    """
    Attributes:
        genre (str): The genre, as returned by `getGenres`.
        count (int | Unset): The maximum number of songs to return. Max 500. Default: 10.
        offset (int | Unset): The offset. Useful if you want to page through the songs in a genre. Default: 0.
        music_folder_id (str | Unset): (Since 1.12.0) Only return albums in the music folder with the given ID. See
            `getMusicFolders`.
    """

    genre: str
    count: int | Unset = 10
    offset: int | Unset = 0
    music_folder_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        genre = self.genre

        count = self.count

        offset = self.offset

        music_folder_id = self.music_folder_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "genre": genre,
            }
        )
        if count is not UNSET:
            field_dict["count"] = count
        if offset is not UNSET:
            field_dict["offset"] = offset
        if music_folder_id is not UNSET:
            field_dict["musicFolderId"] = music_folder_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        genre = d.pop("genre")

        count = d.pop("count", UNSET)

        offset = d.pop("offset", UNSET)

        music_folder_id = d.pop("musicFolderId", UNSET)

        post_get_songs_by_genre_body = cls(
            genre=genre,
            count=count,
            offset=offset,
            music_folder_id=music_folder_id,
        )

        post_get_songs_by_genre_body.additional_properties = d
        return post_get_songs_by_genre_body

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
