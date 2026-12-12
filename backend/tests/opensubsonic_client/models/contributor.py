from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist_id3 import ArtistID3


T = TypeVar("T", bound="Contributor")


@_attrs_define
class Contributor:
    """A contributor artist for a song or an album

    Attributes:
        role (str): The contributor role.
        artist (ArtistID3): An artist from ID3 tags.
        sub_role (str | Unset): The subRole for roles that may require it. Ex: The instrument for the performer role
            (TMCL/performer tags). Note: For consistency between different tag formats, the TIPL sub roles should be
            directly exposed in the role field.
    """

    role: str
    artist: ArtistID3
    sub_role: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        role = self.role

        artist = self.artist.to_dict()

        sub_role = self.sub_role

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "role": role,
                "artist": artist,
            }
        )
        if sub_role is not UNSET:
            field_dict["subRole"] = sub_role

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist_id3 import ArtistID3  # noqa: PLC0415

        d = dict(src_dict)
        role = d.pop("role")

        artist = ArtistID3.from_dict(d.pop("artist"))

        sub_role = d.pop("subRole", UNSET)

        contributor = cls(
            role=role,
            artist=artist,
            sub_role=sub_role,
        )

        contributor.additional_properties = d
        return contributor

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
