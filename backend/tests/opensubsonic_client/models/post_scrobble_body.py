from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostScrobbleBody")


@_attrs_define
class PostScrobbleBody:
    """
    Attributes:
        id (str): A string which uniquely identifies the file to scrobble.
        time (int | Unset): (Since 1.8.0) The time (in milliseconds since 1 Jan 1970) at which the song was listened to.
        submission (bool | Unset): Whether this is a “submission” or a “now playing” notification. Default: True.
    """

    id: str
    time: int | Unset = UNSET
    submission: bool | Unset = True
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        time = self.time

        submission = self.submission

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
            }
        )
        if time is not UNSET:
            field_dict["time"] = time
        if submission is not UNSET:
            field_dict["submission"] = submission

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        time = d.pop("time", UNSET)

        submission = d.pop("submission", UNSET)

        post_scrobble_body = cls(
            id=id,
            time=time,
            submission=submission,
        )

        post_scrobble_body.additional_properties = d
        return post_scrobble_body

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
