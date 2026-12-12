from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.album_list_type import AlbumListType
from ..types import UNSET, Unset

T = TypeVar("T", bound="PostGetAlbumList2Body")


@_attrs_define
class PostGetAlbumList2Body:
    """
    Attributes:
        type_ (AlbumListType): The list type. Must be one of the following: random, newest, highest, frequent, recent.
            Since 1.8.0 you can also use alphabeticalByName or alphabeticalByArtist to page through all albums
            alphabetically, and starred to retrieve starred albums. Since 1.10.1 you can use byYear and byGenre to list
            albums in a given year range or genre.
        size (int | Unset): The number of albums to return. Max 500. Default: 10.
        offset (int | Unset): The list offset. Useful if you for example want to page through the list of newest albums.
            Default: 0.
        from_year (int | Unset): Required if `type=='byYear'`. The first year in the range. If `fromYear` > `toYear` a
            reverse chronological list is returned.
        to_year (int | Unset): Required if `type=='byYear'`. The last year in the range.
        genre (str | Unset): Required if `type=='byGenre'`. The name of the genre, e.g., “Rock”.
        music_folder_id (str | Unset): (Since 1.11.0) Only return albums in the music folder with the given ID. See
            `getMusicFolders`.
    """

    type_: AlbumListType
    size: int | Unset = 10
    offset: int | Unset = 0
    from_year: int | Unset = UNSET
    to_year: int | Unset = UNSET
    genre: str | Unset = UNSET
    music_folder_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_.value

        size = self.size

        offset = self.offset

        from_year = self.from_year

        to_year = self.to_year

        genre = self.genre

        music_folder_id = self.music_folder_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "type": type_,
            }
        )
        if size is not UNSET:
            field_dict["size"] = size
        if offset is not UNSET:
            field_dict["offset"] = offset
        if from_year is not UNSET:
            field_dict["fromYear"] = from_year
        if to_year is not UNSET:
            field_dict["toYear"] = to_year
        if genre is not UNSET:
            field_dict["genre"] = genre
        if music_folder_id is not UNSET:
            field_dict["musicFolderId"] = music_folder_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        type_ = AlbumListType(d.pop("type"))

        size = d.pop("size", UNSET)

        offset = d.pop("offset", UNSET)

        from_year = d.pop("fromYear", UNSET)

        to_year = d.pop("toYear", UNSET)

        genre = d.pop("genre", UNSET)

        music_folder_id = d.pop("musicFolderId", UNSET)

        post_get_album_list_2_body = cls(
            type_=type_,
            size=size,
            offset=offset,
            from_year=from_year,
            to_year=to_year,
            genre=genre,
            music_folder_id=music_folder_id,
        )

        post_get_album_list_2_body.additional_properties = d
        return post_get_album_list_2_body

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
