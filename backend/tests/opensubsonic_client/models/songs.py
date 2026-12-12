from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.child import Child


T = TypeVar("T", bound="Songs")


@_attrs_define
class Songs:
    """Songs list.

    Attributes:
        song (list[Child] | Unset): List of songs
    """

    song: list[Child] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        song: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.song, Unset):
            song = []
            for song_item_data in self.song:
                song_item = song_item_data.to_dict()
                song.append(song_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if song is not UNSET:
            field_dict["song"] = song

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.child import Child  # noqa: PLC0415

        d = dict(src_dict)
        _song = d.pop("song", UNSET)
        song: list[Child] | Unset = UNSET
        if _song is not UNSET:
            song = []
            for song_item_data in _song:
                song_item = Child.from_dict(song_item_data)

                song.append(song_item)

        songs = cls(
            song=song,
        )

        songs.additional_properties = d
        return songs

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
