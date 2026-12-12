from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostUpdatePlaylistBody")


@_attrs_define
class PostUpdatePlaylistBody:
    """
    Attributes:
        playlist_id (str): The playlist ID.
        name (str | Unset): The human-readable name of the playlist.
        comment (str | Unset): The playlist comment.
        public (bool | Unset): `true` if the playlist should be visible to all users, `false` otherwise.
        song_id_to_add (list[str] | Unset): Add this song with this ID to the playlist. Multiple parameters allowed.
        song_index_to_remove (list[int] | Unset): Remove the song at this position in the playlist. Multiple parameters
            allowed.
    """

    playlist_id: str
    name: str | Unset = UNSET
    comment: str | Unset = UNSET
    public: bool | Unset = UNSET
    song_id_to_add: list[str] | Unset = UNSET
    song_index_to_remove: list[int] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        playlist_id = self.playlist_id

        name = self.name

        comment = self.comment

        public = self.public

        song_id_to_add: list[str] | Unset = UNSET
        if not isinstance(self.song_id_to_add, Unset):
            song_id_to_add = self.song_id_to_add

        song_index_to_remove: list[int] | Unset = UNSET
        if not isinstance(self.song_index_to_remove, Unset):
            song_index_to_remove = self.song_index_to_remove

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "playlistId": playlist_id,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name
        if comment is not UNSET:
            field_dict["comment"] = comment
        if public is not UNSET:
            field_dict["public"] = public
        if song_id_to_add is not UNSET:
            field_dict["songIdToAdd"] = song_id_to_add
        if song_index_to_remove is not UNSET:
            field_dict["songIndexToRemove"] = song_index_to_remove

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        playlist_id = d.pop("playlistId")

        name = d.pop("name", UNSET)

        comment = d.pop("comment", UNSET)

        public = d.pop("public", UNSET)

        song_id_to_add = cast(list[str], d.pop("songIdToAdd", UNSET))

        song_index_to_remove = cast(list[int], d.pop("songIndexToRemove", UNSET))

        post_update_playlist_body = cls(
            playlist_id=playlist_id,
            name=name,
            comment=comment,
            public=public,
            song_id_to_add=song_id_to_add,
            song_index_to_remove=song_index_to_remove,
        )

        post_update_playlist_body.additional_properties = d
        return post_update_playlist_body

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
