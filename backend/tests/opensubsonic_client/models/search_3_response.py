from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.search_3_success_response import Search3SuccessResponse
    from ..models.subsonic_failure_response import SubsonicFailureResponse


T = TypeVar("T", bound="Search3Response")


@_attrs_define
class Search3Response:
    """A subsonic-response element with a nested `searchResult3` element on success.

    Attributes:
        subsonic_response (Search3SuccessResponse | SubsonicFailureResponse | Unset):
    """

    subsonic_response: Search3SuccessResponse | SubsonicFailureResponse | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.search_3_success_response import Search3SuccessResponse  # noqa: PLC0415

        subsonic_response: dict[str, Any] | Unset
        if isinstance(self.subsonic_response, Unset):
            subsonic_response = UNSET
        elif isinstance(self.subsonic_response, Search3SuccessResponse):
            subsonic_response = self.subsonic_response.to_dict()
        else:
            subsonic_response = self.subsonic_response.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if subsonic_response is not UNSET:
            field_dict["subsonic-response"] = subsonic_response

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.search_3_success_response import Search3SuccessResponse  # noqa: PLC0415
        from ..models.subsonic_failure_response import SubsonicFailureResponse  # noqa: PLC0415

        d = dict(src_dict)

        def _parse_subsonic_response(
            data: object,
        ) -> Search3SuccessResponse | SubsonicFailureResponse | Unset:
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                subsonic_response_type_0 = Search3SuccessResponse.from_dict(data)

                return subsonic_response_type_0
            except TypeError, ValueError, AttributeError, KeyError:
                pass
            if not isinstance(data, dict):
                raise TypeError()
            subsonic_response_type_1 = SubsonicFailureResponse.from_dict(data)

            return subsonic_response_type_1

        subsonic_response = _parse_subsonic_response(d.pop("subsonic-response", UNSET))

        search_3_response = cls(
            subsonic_response=subsonic_response,
        )

        search_3_response.additional_properties = d
        return search_3_response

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
