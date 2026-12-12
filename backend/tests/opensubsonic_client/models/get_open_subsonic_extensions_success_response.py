from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.subsonic_success_response_status import SubsonicSuccessResponseStatus

if TYPE_CHECKING:
    from ..models.open_subsonic_extension import OpenSubsonicExtension


T = TypeVar("T", bound="GetOpenSubsonicExtensionsSuccessResponse")


@_attrs_define
class GetOpenSubsonicExtensionsSuccessResponse:
    """
    Attributes:
        version (str): The server supported Subsonic API version.
        type_ (str): The server actual name. [Ex: Navidrome or gonic]
        server_version (str): The server version.
        open_subsonic (bool): Must return true if the server support OpenSubsonic API v1
        status (SubsonicSuccessResponseStatus): The command result. `ok`
        open_subsonic_extensions (list[OpenSubsonicExtension]):
    """

    version: str
    type_: str
    server_version: str
    open_subsonic: bool
    status: SubsonicSuccessResponseStatus
    open_subsonic_extensions: list[OpenSubsonicExtension]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        version = self.version

        type_ = self.type_

        server_version = self.server_version

        open_subsonic = self.open_subsonic

        status = self.status.value

        open_subsonic_extensions = []
        for open_subsonic_extensions_item_data in self.open_subsonic_extensions:
            open_subsonic_extensions_item = open_subsonic_extensions_item_data.to_dict()
            open_subsonic_extensions.append(open_subsonic_extensions_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "version": version,
                "type": type_,
                "serverVersion": server_version,
                "openSubsonic": open_subsonic,
                "status": status,
                "openSubsonicExtensions": open_subsonic_extensions,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.open_subsonic_extension import OpenSubsonicExtension  # noqa: PLC0415

        d = dict(src_dict)
        version = d.pop("version")

        type_ = d.pop("type")

        server_version = d.pop("serverVersion")

        open_subsonic = d.pop("openSubsonic")

        status = SubsonicSuccessResponseStatus(d.pop("status"))

        open_subsonic_extensions = []
        _open_subsonic_extensions = d.pop("openSubsonicExtensions")
        for open_subsonic_extensions_item_data in _open_subsonic_extensions:
            open_subsonic_extensions_item = OpenSubsonicExtension.from_dict(
                open_subsonic_extensions_item_data
            )

            open_subsonic_extensions.append(open_subsonic_extensions_item)

        get_open_subsonic_extensions_success_response = cls(
            version=version,
            type_=type_,
            server_version=server_version,
            open_subsonic=open_subsonic,
            status=status,
            open_subsonic_extensions=open_subsonic_extensions,
        )

        get_open_subsonic_extensions_success_response.additional_properties = d
        return get_open_subsonic_extensions_success_response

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
