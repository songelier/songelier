from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.child import Child


T = TypeVar("T", bound="Directory")


@_attrs_define
class Directory:
    """Directory.

    Attributes:
        id (str): The id
        name (str): The directory name
        parent (str | Unset): Parent item
        starred (datetime.datetime | Unset): Starred date [ISO 8601]
        user_rating (int | Unset): The user rating [1-5]
        average_rating (float | Unset): The average rating [1-5]
        play_count (int | Unset): The play count
        child (list[Child] | Unset): The directory content
    """

    id: str
    name: str
    parent: str | Unset = UNSET
    starred: datetime.datetime | Unset = UNSET
    user_rating: int | Unset = UNSET
    average_rating: float | Unset = UNSET
    play_count: int | Unset = UNSET
    child: list[Child] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        parent = self.parent

        starred: str | Unset = UNSET
        if not isinstance(self.starred, Unset):
            starred = self.starred.isoformat()

        user_rating = self.user_rating

        average_rating = self.average_rating

        play_count = self.play_count

        child: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.child, Unset):
            child = []
            for child_item_data in self.child:
                child_item = child_item_data.to_dict()
                child.append(child_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
            }
        )
        if parent is not UNSET:
            field_dict["parent"] = parent
        if starred is not UNSET:
            field_dict["starred"] = starred
        if user_rating is not UNSET:
            field_dict["userRating"] = user_rating
        if average_rating is not UNSET:
            field_dict["averageRating"] = average_rating
        if play_count is not UNSET:
            field_dict["playCount"] = play_count
        if child is not UNSET:
            field_dict["child"] = child

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.child import Child  # noqa: PLC0415

        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        parent = d.pop("parent", UNSET)

        _starred = d.pop("starred", UNSET)
        starred: datetime.datetime | Unset
        if isinstance(_starred, Unset):
            starred = UNSET
        else:
            starred = datetime.datetime.fromisoformat(_starred)

        user_rating = d.pop("userRating", UNSET)

        average_rating = d.pop("averageRating", UNSET)

        play_count = d.pop("playCount", UNSET)

        _child = d.pop("child", UNSET)
        child: list[Child] | Unset = UNSET
        if _child is not UNSET:
            child = []
            for child_item_data in _child:
                child_item = Child.from_dict(child_item_data)

                child.append(child_item)

        directory = cls(
            id=id,
            name=name,
            parent=parent,
            starred=starred,
            user_rating=user_rating,
            average_rating=average_rating,
            play_count=play_count,
            child=child,
        )

        directory.additional_properties = d
        return directory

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
