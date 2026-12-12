from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.album_id3 import AlbumID3


T = TypeVar("T", bound="ArtistWithAlbumsID3")


@_attrs_define
class ArtistWithAlbumsID3:
    """
    Attributes:
        id (str): The id of the artist
        name (str): The artist name.
        album (list[AlbumID3]): Artist albums
        cover_art (str | Unset): A covertArt id.
        artist_image_url (str | Unset): An url to an external image source.
        album_count (int | Unset): Artist album count.
        starred (datetime.datetime | Unset): Date the artist was starred. [ISO 8601]
        music_brainz_id (str | Unset): The artist MusicBrainzID.
        sort_name (str | Unset): The artist sort name.
        disambiguation (str | Unset): A short human-readable comment, meant to be shown to users to distinguish between
            artists with the same name (e.g. 'French electronic duo').
        roles (list[str] | Unset): The list of all roles this artist has in the library.
    """

    id: str
    name: str
    album: list[AlbumID3]
    cover_art: str | Unset = UNSET
    artist_image_url: str | Unset = UNSET
    album_count: int | Unset = UNSET
    starred: datetime.datetime | Unset = UNSET
    music_brainz_id: str | Unset = UNSET
    sort_name: str | Unset = UNSET
    disambiguation: str | Unset = UNSET
    roles: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        album = []
        for album_item_data in self.album:
            album_item = album_item_data.to_dict()
            album.append(album_item)

        cover_art = self.cover_art

        artist_image_url = self.artist_image_url

        album_count = self.album_count

        starred: str | Unset = UNSET
        if not isinstance(self.starred, Unset):
            starred = self.starred.isoformat()

        music_brainz_id = self.music_brainz_id

        sort_name = self.sort_name

        disambiguation = self.disambiguation

        roles: list[str] | Unset = UNSET
        if not isinstance(self.roles, Unset):
            roles = self.roles

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
                "album": album,
            }
        )
        if cover_art is not UNSET:
            field_dict["coverArt"] = cover_art
        if artist_image_url is not UNSET:
            field_dict["artistImageUrl"] = artist_image_url
        if album_count is not UNSET:
            field_dict["albumCount"] = album_count
        if starred is not UNSET:
            field_dict["starred"] = starred
        if music_brainz_id is not UNSET:
            field_dict["musicBrainzId"] = music_brainz_id
        if sort_name is not UNSET:
            field_dict["sortName"] = sort_name
        if disambiguation is not UNSET:
            field_dict["disambiguation"] = disambiguation
        if roles is not UNSET:
            field_dict["roles"] = roles

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.album_id3 import AlbumID3  # noqa: PLC0415

        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        album = []
        _album = d.pop("album")
        for album_item_data in _album:
            album_item = AlbumID3.from_dict(album_item_data)

            album.append(album_item)

        cover_art = d.pop("coverArt", UNSET)

        artist_image_url = d.pop("artistImageUrl", UNSET)

        album_count = d.pop("albumCount", UNSET)

        _starred = d.pop("starred", UNSET)
        starred: datetime.datetime | Unset
        if isinstance(_starred, Unset):
            starred = UNSET
        else:
            starred = datetime.datetime.fromisoformat(_starred)

        music_brainz_id = d.pop("musicBrainzId", UNSET)

        sort_name = d.pop("sortName", UNSET)

        disambiguation = d.pop("disambiguation", UNSET)

        roles = cast(list[str], d.pop("roles", UNSET))

        artist_with_albums_id3 = cls(
            id=id,
            name=name,
            album=album,
            cover_art=cover_art,
            artist_image_url=artist_image_url,
            album_count=album_count,
            starred=starred,
            music_brainz_id=music_brainz_id,
            sort_name=sort_name,
            disambiguation=disambiguation,
            roles=roles,
        )

        artist_with_albums_id3.additional_properties = d
        return artist_with_albums_id3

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
