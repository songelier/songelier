from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DiscTitle")


@_attrs_define
class DiscTitle:
    """A disc title for an album with an optional cover art

    Attributes:
        disc (int): The disc number.
        title (str): The name of the disc.
        cover_art (str | Unset): The cover art ID of the disc.
    """

    disc: int
    title: str
    cover_art: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        disc = self.disc

        title = self.title

        cover_art = self.cover_art

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "disc": disc,
                "title": title,
            }
        )
        if cover_art is not UNSET:
            field_dict["coverArt"] = cover_art

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        disc = d.pop("disc")

        title = d.pop("title")

        cover_art = d.pop("coverArt", UNSET)

        disc_title = cls(
            disc=disc,
            title=title,
            cover_art=cover_art,
        )

        disc_title.additional_properties = d
        return disc_title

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
