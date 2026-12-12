from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist import Artist
    from ..models.child import Child


T = TypeVar("T", bound="Starred")


@_attrs_define
class Starred:
    """starred.

    Attributes:
        artist (list[Artist] | Unset): Starred artists
        album (list[Child] | Unset): Starred albums
        song (list[Child] | Unset): Starred songs
    """

    artist: list[Artist] | Unset = UNSET
    album: list[Child] | Unset = UNSET
    song: list[Child] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        artist: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.artist, Unset):
            artist = []
            for artist_item_data in self.artist:
                artist_item = artist_item_data.to_dict()
                artist.append(artist_item)

        album: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.album, Unset):
            album = []
            for album_item_data in self.album:
                album_item = album_item_data.to_dict()
                album.append(album_item)

        song: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.song, Unset):
            song = []
            for song_item_data in self.song:
                song_item = song_item_data.to_dict()
                song.append(song_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if artist is not UNSET:
            field_dict["artist"] = artist
        if album is not UNSET:
            field_dict["album"] = album
        if song is not UNSET:
            field_dict["song"] = song

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist import Artist  # noqa: PLC0415
        from ..models.child import Child  # noqa: PLC0415

        d = dict(src_dict)
        _artist = d.pop("artist", UNSET)
        artist: list[Artist] | Unset = UNSET
        if _artist is not UNSET:
            artist = []
            for artist_item_data in _artist:
                artist_item = Artist.from_dict(artist_item_data)

                artist.append(artist_item)

        _album = d.pop("album", UNSET)
        album: list[Child] | Unset = UNSET
        if _album is not UNSET:
            album = []
            for album_item_data in _album:
                album_item = Child.from_dict(album_item_data)

                album.append(album_item)

        _song = d.pop("song", UNSET)
        song: list[Child] | Unset = UNSET
        if _song is not UNSET:
            song = []
            for song_item_data in _song:
                song_item = Child.from_dict(song_item_data)

                song.append(song_item)

        starred = cls(
            artist=artist,
            album=album,
            song=song,
        )

        starred.additional_properties = d
        return starred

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
