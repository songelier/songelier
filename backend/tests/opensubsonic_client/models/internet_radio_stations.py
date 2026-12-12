from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.internet_radio_station import InternetRadioStation


T = TypeVar("T", bound="InternetRadioStations")


@_attrs_define
class InternetRadioStations:
    """internetRadioStations.

    Attributes:
        internet_radio_station (list[InternetRadioStation] | Unset): A list of internetRadioStation
    """

    internet_radio_station: list[InternetRadioStation] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        internet_radio_station: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.internet_radio_station, Unset):
            internet_radio_station = []
            for internet_radio_station_item_data in self.internet_radio_station:
                internet_radio_station_item = internet_radio_station_item_data.to_dict()
                internet_radio_station.append(internet_radio_station_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if internet_radio_station is not UNSET:
            field_dict["internetRadioStation"] = internet_radio_station

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.internet_radio_station import InternetRadioStation  # noqa: PLC0415

        d = dict(src_dict)
        _internet_radio_station = d.pop("internetRadioStation", UNSET)
        internet_radio_station: list[InternetRadioStation] | Unset = UNSET
        if _internet_radio_station is not UNSET:
            internet_radio_station = []
            for internet_radio_station_item_data in _internet_radio_station:
                internet_radio_station_item = InternetRadioStation.from_dict(
                    internet_radio_station_item_data
                )

                internet_radio_station.append(internet_radio_station_item)

        internet_radio_stations = cls(
            internet_radio_station=internet_radio_station,
        )

        internet_radio_stations.additional_properties = d
        return internet_radio_stations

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
