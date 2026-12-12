from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostGetRandomSongsBody")


@_attrs_define
class PostGetRandomSongsBody:
    """
    Attributes:
        size (int | Unset): The maximum number of songs to return. Max 500. Default: 10.
        genre (str | Unset): Only returns songs belonging to this genre.
        from_year (int | Unset): (Since 1.9.0) Only return songs from this year or later.
        to_year (int | Unset): Only return songs published before or in this year.
        music_folder_id (str | Unset): Only return songs in the music folder with the given ID. See `getMusicFolders`.
    """

    size: int | Unset = 10
    genre: str | Unset = UNSET
    from_year: int | Unset = UNSET
    to_year: int | Unset = UNSET
    music_folder_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        size = self.size

        genre = self.genre

        from_year = self.from_year

        to_year = self.to_year

        music_folder_id = self.music_folder_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if size is not UNSET:
            field_dict["size"] = size
        if genre is not UNSET:
            field_dict["genre"] = genre
        if from_year is not UNSET:
            field_dict["fromYear"] = from_year
        if to_year is not UNSET:
            field_dict["toYear"] = to_year
        if music_folder_id is not UNSET:
            field_dict["musicFolderId"] = music_folder_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        size = d.pop("size", UNSET)

        genre = d.pop("genre", UNSET)

        from_year = d.pop("fromYear", UNSET)

        to_year = d.pop("toYear", UNSET)

        music_folder_id = d.pop("musicFolderId", UNSET)

        post_get_random_songs_body = cls(
            size=size,
            genre=genre,
            from_year=from_year,
            to_year=to_year,
            music_folder_id=music_folder_id,
        )

        post_get_random_songs_body.additional_properties = d
        return post_get_random_songs_body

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
