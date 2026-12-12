from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist import Artist


T = TypeVar("T", bound="Index")


@_attrs_define
class Index:
    """An indexed artist list.

    Attributes:
        name (str): Index name
        artist (list[Artist] | Unset): Artist list
    """

    name: str
    artist: list[Artist] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        artist: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.artist, Unset):
            artist = []
            for artist_item_data in self.artist:
                artist_item = artist_item_data.to_dict()
                artist.append(artist_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if artist is not UNSET:
            field_dict["artist"] = artist

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist import Artist  # noqa: PLC0415

        d = dict(src_dict)
        name = d.pop("name")

        _artist = d.pop("artist", UNSET)
        artist: list[Artist] | Unset = UNSET
        if _artist is not UNSET:
            artist = []
            for artist_item_data in _artist:
                artist_item = Artist.from_dict(artist_item_data)

                artist.append(artist_item)

        index = cls(
            name=name,
            artist=artist,
        )

        index.additional_properties = d
        return index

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
