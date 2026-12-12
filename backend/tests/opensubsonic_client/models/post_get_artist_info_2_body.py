from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostGetArtistInfo2Body")


@_attrs_define
class PostGetArtistInfo2Body:
    """
    Attributes:
        id (str): The artist, album or song ID.
        count (int | Unset): Max number of similar artists to return. Default: 20.
        include_not_present (bool | Unset): Whether to return artists that are not present in the media library.
            Default: False.
    """

    id: str
    count: int | Unset = 20
    include_not_present: bool | Unset = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        count = self.count

        include_not_present = self.include_not_present

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
            }
        )
        if count is not UNSET:
            field_dict["count"] = count
        if include_not_present is not UNSET:
            field_dict["includeNotPresent"] = include_not_present

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        count = d.pop("count", UNSET)

        include_not_present = d.pop("includeNotPresent", UNSET)

        post_get_artist_info_2_body = cls(
            id=id,
            count=count,
            include_not_present=include_not_present,
        )

        post_get_artist_info_2_body.additional_properties = d
        return post_get_artist_info_2_body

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
