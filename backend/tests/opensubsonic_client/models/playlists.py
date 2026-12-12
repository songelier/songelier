from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.playlist import Playlist


T = TypeVar("T", bound="Playlists")


@_attrs_define
class Playlists:
    """Playlists.

    Attributes:
        playlist (list[Playlist] | Unset): The playlists
    """

    playlist: list[Playlist] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        playlist: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.playlist, Unset):
            playlist = []
            for playlist_item_data in self.playlist:
                playlist_item = playlist_item_data.to_dict()
                playlist.append(playlist_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if playlist is not UNSET:
            field_dict["playlist"] = playlist

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.playlist import Playlist  # noqa: PLC0415

        d = dict(src_dict)
        _playlist = d.pop("playlist", UNSET)
        playlist: list[Playlist] | Unset = UNSET
        if _playlist is not UNSET:
            playlist = []
            for playlist_item_data in _playlist:
                playlist_item = Playlist.from_dict(playlist_item_data)

                playlist.append(playlist_item)

        playlists = cls(
            playlist=playlist,
        )

        playlists.additional_properties = d
        return playlists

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
