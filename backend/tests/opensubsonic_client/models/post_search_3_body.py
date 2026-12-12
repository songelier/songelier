from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostSearch3Body")


@_attrs_define
class PostSearch3Body:
    """
    Attributes:
        query (str): Search query. Servers must support an empty query and return all the data to allow clients to
            properly access all the media information for offline sync.
        artist_count (int | Unset): Maximum number of artists to return. Default: 20.
        artist_offset (int | Unset): Search result offset for artists. Used for paging. Default: 0.
        album_count (int | Unset): Maximum number of albums to return. Default: 20.
        album_offset (int | Unset): Search result offset for albums. Used for paging. Default: 0.
        song_count (int | Unset): Maximum number of songs to return. Default: 20.
        song_offset (int | Unset): Search result offset for songs. Used for paging. Default: 0.
        music_folder_id (str | Unset): (Since 1.12.0) Only return albums in the music folder with the given ID. See
            `getMusicFolders`.
    """

    query: str
    artist_count: int | Unset = 20
    artist_offset: int | Unset = 0
    album_count: int | Unset = 20
    album_offset: int | Unset = 0
    song_count: int | Unset = 20
    song_offset: int | Unset = 0
    music_folder_id: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        query = self.query

        artist_count = self.artist_count

        artist_offset = self.artist_offset

        album_count = self.album_count

        album_offset = self.album_offset

        song_count = self.song_count

        song_offset = self.song_offset

        music_folder_id = self.music_folder_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "query": query,
            }
        )
        if artist_count is not UNSET:
            field_dict["artistCount"] = artist_count
        if artist_offset is not UNSET:
            field_dict["artistOffset"] = artist_offset
        if album_count is not UNSET:
            field_dict["albumCount"] = album_count
        if album_offset is not UNSET:
            field_dict["albumOffset"] = album_offset
        if song_count is not UNSET:
            field_dict["songCount"] = song_count
        if song_offset is not UNSET:
            field_dict["songOffset"] = song_offset
        if music_folder_id is not UNSET:
            field_dict["musicFolderId"] = music_folder_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        query = d.pop("query")

        artist_count = d.pop("artistCount", UNSET)

        artist_offset = d.pop("artistOffset", UNSET)

        album_count = d.pop("albumCount", UNSET)

        album_offset = d.pop("albumOffset", UNSET)

        song_count = d.pop("songCount", UNSET)

        song_offset = d.pop("songOffset", UNSET)

        music_folder_id = d.pop("musicFolderId", UNSET)

        post_search_3_body = cls(
            query=query,
            artist_count=artist_count,
            artist_offset=artist_offset,
            album_count=album_count,
            album_offset=album_offset,
            song_count=song_count,
            song_offset=song_offset,
            music_folder_id=music_folder_id,
        )

        post_search_3_body.additional_properties = d
        return post_search_3_body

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
