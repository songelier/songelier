from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ReplayGain")


@_attrs_define
class ReplayGain:
    """The replay gain data of a song. Note: If the data is not present the field must be ommited in the answer. (But the
    replayGain field on Child must always be present)

        Attributes:
            track_gain (float | Unset): The track replay gain value. (In Db)
            album_gain (float | Unset): The album replay gain value. (In Db)
            track_peak (float | Unset): The track peak value. (Must be positive)
            album_peak (float | Unset): The album peak value. (Must be positive)
            base_gain (float | Unset): The base gain value. (In Db) (Ogg Opus Output Gain for example)
            fallback_gain (float | Unset): An optional fallback gain that clients should apply when the corresponding gain
                value is missing. (Can be computed from the tracks or exposed as an user setting.)
    """

    track_gain: float | Unset = UNSET
    album_gain: float | Unset = UNSET
    track_peak: float | Unset = UNSET
    album_peak: float | Unset = UNSET
    base_gain: float | Unset = UNSET
    fallback_gain: float | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        track_gain = self.track_gain

        album_gain = self.album_gain

        track_peak = self.track_peak

        album_peak = self.album_peak

        base_gain = self.base_gain

        fallback_gain = self.fallback_gain

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if track_gain is not UNSET:
            field_dict["trackGain"] = track_gain
        if album_gain is not UNSET:
            field_dict["albumGain"] = album_gain
        if track_peak is not UNSET:
            field_dict["trackPeak"] = track_peak
        if album_peak is not UNSET:
            field_dict["albumPeak"] = album_peak
        if base_gain is not UNSET:
            field_dict["baseGain"] = base_gain
        if fallback_gain is not UNSET:
            field_dict["fallbackGain"] = fallback_gain

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        track_gain = d.pop("trackGain", UNSET)

        album_gain = d.pop("albumGain", UNSET)

        track_peak = d.pop("trackPeak", UNSET)

        album_peak = d.pop("albumPeak", UNSET)

        base_gain = d.pop("baseGain", UNSET)

        fallback_gain = d.pop("fallbackGain", UNSET)

        replay_gain = cls(
            track_gain=track_gain,
            album_gain=album_gain,
            track_peak=track_peak,
            album_peak=album_peak,
            base_gain=base_gain,
            fallback_gain=fallback_gain,
        )

        replay_gain.additional_properties = d
        return replay_gain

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
