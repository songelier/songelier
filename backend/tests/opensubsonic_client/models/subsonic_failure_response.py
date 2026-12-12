from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.subsonic_failure_response_status import SubsonicFailureResponseStatus

if TYPE_CHECKING:
    from ..models.subsonic_error import SubsonicError


T = TypeVar("T", bound="SubsonicFailureResponse")


@_attrs_define
class SubsonicFailureResponse:
    """
    Attributes:
        version (str): The server supported Subsonic API version.
        type_ (str): The server actual name. [Ex: Navidrome or gonic]
        server_version (str): The server version.
        open_subsonic (bool): Must return true if the server support OpenSubsonic API v1
        status (SubsonicFailureResponseStatus): The command result. `failed`
        error (SubsonicError):  Example: {'code': 42, 'message': 'Authentication mechanism not supported. Use API keys',
            'helpUrl': 'https://example.org/users/apiKey'}.
    """

    version: str
    type_: str
    server_version: str
    open_subsonic: bool
    status: SubsonicFailureResponseStatus
    error: SubsonicError
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        version = self.version

        type_ = self.type_

        server_version = self.server_version

        open_subsonic = self.open_subsonic

        status = self.status.value

        error = self.error.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "version": version,
                "type": type_,
                "serverVersion": server_version,
                "openSubsonic": open_subsonic,
                "status": status,
                "error": error,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.subsonic_error import SubsonicError  # noqa: PLC0415

        d = dict(src_dict)
        version = d.pop("version")

        type_ = d.pop("type")

        server_version = d.pop("serverVersion")

        open_subsonic = d.pop("openSubsonic")

        status = SubsonicFailureResponseStatus(d.pop("status"))

        error = SubsonicError.from_dict(d.pop("error"))

        subsonic_failure_response = cls(
            version=version,
            type_=type_,
            server_version=server_version,
            open_subsonic=open_subsonic,
            status=status,
            error=error,
        )

        subsonic_failure_response.additional_properties = d
        return subsonic_failure_response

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
