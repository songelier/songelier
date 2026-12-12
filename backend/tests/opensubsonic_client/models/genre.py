from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="Genre")


@_attrs_define
class Genre:
    """A genre.

    Attributes:
        value (str): Genre name
        song_count (int): Genre song count
        album_count (int): Genre album count
    """

    value: str
    song_count: int
    album_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        value = self.value

        song_count = self.song_count

        album_count = self.album_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "value": value,
                "songCount": song_count,
                "albumCount": album_count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        value = d.pop("value")

        song_count = d.pop("songCount")

        album_count = d.pop("albumCount")

        genre = cls(
            value=value,
            song_count=song_count,
            album_count=album_count,
        )

        genre.additional_properties = d
        return genre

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
