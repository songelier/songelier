from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="InternetRadioStation")


@_attrs_define
class InternetRadioStation:
    """An internetRadioStation.

    Attributes:
        id (str): The Id
        name (str): The name
        stream_url (str): The streamUrl
        home_page_url (str | Unset): The home page URL for the station.
        cover_art (str | Unset): The cover art id.
    """

    id: str
    name: str
    stream_url: str
    home_page_url: str | Unset = UNSET
    cover_art: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        stream_url = self.stream_url

        home_page_url = self.home_page_url

        cover_art = self.cover_art

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
                "streamUrl": stream_url,
            }
        )
        if home_page_url is not UNSET:
            field_dict["homePageUrl"] = home_page_url
        if cover_art is not UNSET:
            field_dict["coverArt"] = cover_art

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        stream_url = d.pop("streamUrl")

        home_page_url = d.pop("homePageUrl", UNSET)

        cover_art = d.pop("coverArt", UNSET)

        internet_radio_station = cls(
            id=id,
            name=name,
            stream_url=stream_url,
            home_page_url=home_page_url,
            cover_art=cover_art,
        )

        internet_radio_station.additional_properties = d
        return internet_radio_station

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
