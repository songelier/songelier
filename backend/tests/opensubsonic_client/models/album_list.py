from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.child import Child


T = TypeVar("T", bound="AlbumList")


@_attrs_define
class AlbumList:
    """Album list.

    Attributes:
        album (list[Child] | Unset): Artist albums
    """

    album: list[Child] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        album: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.album, Unset):
            album = []
            for album_item_data in self.album:
                album_item = album_item_data.to_dict()
                album.append(album_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if album is not UNSET:
            field_dict["album"] = album

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.child import Child  # noqa: PLC0415

        d = dict(src_dict)
        _album = d.pop("album", UNSET)
        album: list[Child] | Unset = UNSET
        if _album is not UNSET:
            album = []
            for album_item_data in _album:
                album_item = Child.from_dict(album_item_data)

                album.append(album_item)

        album_list = cls(
            album=album,
        )

        album_list.additional_properties = d
        return album_list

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
