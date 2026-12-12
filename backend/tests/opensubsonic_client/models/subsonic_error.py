from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.subsonic_error_code import SubsonicErrorCode
from ..types import UNSET, Unset

T = TypeVar("T", bound="SubsonicError")


@_attrs_define
class SubsonicError:
    """
    Example:
        {'code': 42, 'message': 'Authentication mechanism not supported. Use API keys', 'helpUrl':
            'https://example.org/users/apiKey'}

    Attributes:
        code (SubsonicErrorCode): The error code.
            * 0: A generic error.
            * 10: Required parameter is missing.
            * 20: Incompatible Subsonic REST protocol version. Client must upgrade.
            * 30: Incompatible Subsonic REST protocol version. Server must upgrade.
            * 40: Wrong username or password.
            * 41: Token authentication not supported for LDAP users.
            * 42: Provided authentication mechanism not supported.
            * 43: Multiple conflicting authentication mechanisms provided.
            * 44: Invalid API key.
            * 50: User is not authorized for the given operation.
            * 60: The trial period for the Subsonic server is over. Please upgrade to Subsonic Premium. Visit subsonic.org
            for details.
            * 70: The requested data was not found.
        message (str | Unset): The optional error message
        help_url (str | Unset): A URL (documentation, configuration, etc) which may provide additional context for the
            error)
    """

    code: SubsonicErrorCode
    message: str | Unset = UNSET
    help_url: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        code = self.code.value

        message = self.message

        help_url = self.help_url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "code": code,
            }
        )
        if message is not UNSET:
            field_dict["message"] = message
        if help_url is not UNSET:
            field_dict["helpUrl"] = help_url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        code = SubsonicErrorCode(d.pop("code"))

        message = d.pop("message", UNSET)

        help_url = d.pop("helpUrl", UNSET)

        subsonic_error = cls(
            code=code,
            message=message,
            help_url=help_url,
        )

        subsonic_error.additional_properties = d
        return subsonic_error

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
