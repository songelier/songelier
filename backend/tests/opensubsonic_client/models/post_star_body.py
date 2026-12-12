from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostStarBody")


@_attrs_define
class PostStarBody:
    """
    Attributes:
        id (list[str] | Unset): The ID of the file (song) or folder (album/artist) to star. Multiple parameters allowed.
        album_id (list[str] | Unset): The ID of an album to star. Use this rather than `id` if the client accesses the
            media collection according to ID3 tags rather than file structure. Multiple parameters allowed.
        artist_id (list[str] | Unset): The ID of an artist to star. Use this rather than `id` if the client accesses the
            media collection according to ID3 tags rather than file structure. Multiple parameters allowed.
    """

    id: list[str] | Unset = UNSET
    album_id: list[str] | Unset = UNSET
    artist_id: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id: list[str] | Unset = UNSET
        if not isinstance(self.id, Unset):
            id = self.id

        album_id: list[str] | Unset = UNSET
        if not isinstance(self.album_id, Unset):
            album_id = self.album_id

        artist_id: list[str] | Unset = UNSET
        if not isinstance(self.artist_id, Unset):
            artist_id = self.artist_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if id is not UNSET:
            field_dict["id"] = id
        if album_id is not UNSET:
            field_dict["albumId"] = album_id
        if artist_id is not UNSET:
            field_dict["artistId"] = artist_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = cast(list[str], d.pop("id", UNSET))

        album_id = cast(list[str], d.pop("albumId", UNSET))

        artist_id = cast(list[str], d.pop("artistId", UNSET))

        post_star_body = cls(
            id=id,
            album_id=album_id,
            artist_id=artist_id,
        )

        post_star_body.additional_properties = d
        return post_star_body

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
