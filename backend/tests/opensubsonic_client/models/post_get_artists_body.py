from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostGetArtistsBody")


@_attrs_define
class PostGetArtistsBody:
    """
    Attributes:
        music_folder_id (str | Unset): If specified, only return artists in the music folder with the given ID. See
            `getMusicFolders`.
    """

    music_folder_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        music_folder_id = self.music_folder_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if music_folder_id is not UNSET:
            field_dict["musicFolderId"] = music_folder_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        music_folder_id = d.pop("musicFolderId", UNSET)

        post_get_artists_body = cls(
            music_folder_id=music_folder_id,
        )

        post_get_artists_body.additional_properties = d
        return post_get_artists_body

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
