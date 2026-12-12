from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="Artist")


@_attrs_define
class Artist:
    """Artist details.

    Attributes:
        id (str): Artist id
        name (str): Artist name
        artist_image_url (str | Unset): Artist image url
        starred (datetime.datetime | Unset): Artist starred date [ISO 8601]
        user_rating (int | Unset): Artist rating [1-5]
        average_rating (float | Unset): Artist average rating [1.0-5.0]
    """

    id: str
    name: str
    artist_image_url: str | Unset = UNSET
    starred: datetime.datetime | Unset = UNSET
    user_rating: int | Unset = UNSET
    average_rating: float | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        artist_image_url = self.artist_image_url

        starred: str | Unset = UNSET
        if not isinstance(self.starred, Unset):
            starred = self.starred.isoformat()

        user_rating = self.user_rating

        average_rating = self.average_rating

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
            }
        )
        if artist_image_url is not UNSET:
            field_dict["artistImageUrl"] = artist_image_url
        if starred is not UNSET:
            field_dict["starred"] = starred
        if user_rating is not UNSET:
            field_dict["userRating"] = user_rating
        if average_rating is not UNSET:
            field_dict["averageRating"] = average_rating

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        artist_image_url = d.pop("artistImageUrl", UNSET)

        _starred = d.pop("starred", UNSET)
        starred: datetime.datetime | Unset
        if isinstance(_starred, Unset):
            starred = UNSET
        else:
            starred = datetime.datetime.fromisoformat(_starred)

        user_rating = d.pop("userRating", UNSET)

        average_rating = d.pop("averageRating", UNSET)

        artist = cls(
            id=id,
            name=name,
            artist_image_url=artist_image_url,
            starred=starred,
            user_rating=user_rating,
            average_rating=average_rating,
        )

        artist.additional_properties = d
        return artist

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
