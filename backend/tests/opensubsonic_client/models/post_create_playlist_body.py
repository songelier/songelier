from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostCreatePlaylistBody")


@_attrs_define
class PostCreatePlaylistBody:
    """
    Attributes:
        playlist_id (str | Unset): The playlist ID. Required if updating an existing playlist.
        name (str | Unset): The human-readable name of the playlist. Required if creating a new playlist.
        song_id (list[str] | Unset): ID of a song in the playlist. Use one `songId` parameter for each song in the
            playlist.
    """

    playlist_id: str | Unset = UNSET
    name: str | Unset = UNSET
    song_id: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        playlist_id = self.playlist_id

        name = self.name

        song_id: list[str] | Unset = UNSET
        if not isinstance(self.song_id, Unset):
            song_id = self.song_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if playlist_id is not UNSET:
            field_dict["playlistId"] = playlist_id
        if name is not UNSET:
            field_dict["name"] = name
        if song_id is not UNSET:
            field_dict["songId"] = song_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        playlist_id = d.pop("playlistId", UNSET)

        name = d.pop("name", UNSET)

        song_id = cast(list[str], d.pop("songId", UNSET))

        post_create_playlist_body = cls(
            playlist_id=playlist_id,
            name=name,
            song_id=song_id,
        )

        post_create_playlist_body.additional_properties = d
        return post_create_playlist_body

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
