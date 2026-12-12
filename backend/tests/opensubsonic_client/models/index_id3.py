from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist_id3 import ArtistID3


T = TypeVar("T", bound="IndexID3")


@_attrs_define
class IndexID3:
    """An indexed artist list by ID3 tags.

    Attributes:
        name (str): Index name
        artist (list[ArtistID3] | Unset): Artist list
    """

    name: str
    artist: list[ArtistID3] | Unset = UNSET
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
        from ..models.artist_id3 import ArtistID3  # noqa: PLC0415

        d = dict(src_dict)
        name = d.pop("name")

        _artist = d.pop("artist", UNSET)
        artist: list[ArtistID3] | Unset = UNSET
        if _artist is not UNSET:
            artist = []
            for artist_item_data in _artist:
                artist_item = ArtistID3.from_dict(artist_item_data)

                artist.append(artist_item)

        index_id3 = cls(
            name=name,
            artist=artist,
        )

        index_id3.additional_properties = d
        return index_id3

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
