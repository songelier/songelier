from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="License")


@_attrs_define
class License:
    """getLicense result.

    Attributes:
        valid (bool): The status of the license
        email (str | Unset): User email
        license_expires (datetime.datetime | Unset): End of license date. [ISO 8601]
        trial_expires (datetime.datetime | Unset): End of trial date. [ISO 8601]
    """

    valid: bool
    email: str | Unset = UNSET
    license_expires: datetime.datetime | Unset = UNSET
    trial_expires: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        valid = self.valid

        email = self.email

        license_expires: str | Unset = UNSET
        if not isinstance(self.license_expires, Unset):
            license_expires = self.license_expires.isoformat()

        trial_expires: str | Unset = UNSET
        if not isinstance(self.trial_expires, Unset):
            trial_expires = self.trial_expires.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "valid": valid,
            }
        )
        if email is not UNSET:
            field_dict["email"] = email
        if license_expires is not UNSET:
            field_dict["licenseExpires"] = license_expires
        if trial_expires is not UNSET:
            field_dict["trialExpires"] = trial_expires

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        valid = d.pop("valid")

        email = d.pop("email", UNSET)

        _license_expires = d.pop("licenseExpires", UNSET)
        license_expires: datetime.datetime | Unset
        if isinstance(_license_expires, Unset):
            license_expires = UNSET
        else:
            license_expires = datetime.datetime.fromisoformat(_license_expires)

        _trial_expires = d.pop("trialExpires", UNSET)
        trial_expires: datetime.datetime | Unset
        if isinstance(_trial_expires, Unset):
            trial_expires = UNSET
        else:
            trial_expires = datetime.datetime.fromisoformat(_trial_expires)

        license_ = cls(
            valid=valid,
            email=email,
            license_expires=license_expires,
            trial_expires=trial_expires,
        )

        license_.additional_properties = d
        return license_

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
