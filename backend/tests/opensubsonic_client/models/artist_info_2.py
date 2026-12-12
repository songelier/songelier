from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist_id3 import ArtistID3


T = TypeVar("T", bound="ArtistInfo2")


@_attrs_define
class ArtistInfo2:
    """Artist info.

    Attributes:
        biography (str | Unset): Artist biography
        music_brainz_id (str | Unset): Artist musicBrainzId
        last_fm_url (str | Unset): Artist lastFmUrl
        small_image_url (str | Unset): Artist smallImageUrl
        medium_image_url (str | Unset): Artist mediumImageUrl
        large_image_url (str | Unset): Artist largeImageUrl
        similar_artist (list[ArtistID3] | Unset): Similar artists
    """

    biography: str | Unset = UNSET
    music_brainz_id: str | Unset = UNSET
    last_fm_url: str | Unset = UNSET
    small_image_url: str | Unset = UNSET
    medium_image_url: str | Unset = UNSET
    large_image_url: str | Unset = UNSET
    similar_artist: list[ArtistID3] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        biography = self.biography

        music_brainz_id = self.music_brainz_id

        last_fm_url = self.last_fm_url

        small_image_url = self.small_image_url

        medium_image_url = self.medium_image_url

        large_image_url = self.large_image_url

        similar_artist: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.similar_artist, Unset):
            similar_artist = []
            for similar_artist_item_data in self.similar_artist:
                similar_artist_item = similar_artist_item_data.to_dict()
                similar_artist.append(similar_artist_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if biography is not UNSET:
            field_dict["biography"] = biography
        if music_brainz_id is not UNSET:
            field_dict["musicBrainzId"] = music_brainz_id
        if last_fm_url is not UNSET:
            field_dict["lastFmUrl"] = last_fm_url
        if small_image_url is not UNSET:
            field_dict["smallImageUrl"] = small_image_url
        if medium_image_url is not UNSET:
            field_dict["mediumImageUrl"] = medium_image_url
        if large_image_url is not UNSET:
            field_dict["largeImageUrl"] = large_image_url
        if similar_artist is not UNSET:
            field_dict["similarArtist"] = similar_artist

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist_id3 import ArtistID3  # noqa: PLC0415

        d = dict(src_dict)
        biography = d.pop("biography", UNSET)

        music_brainz_id = d.pop("musicBrainzId", UNSET)

        last_fm_url = d.pop("lastFmUrl", UNSET)

        small_image_url = d.pop("smallImageUrl", UNSET)

        medium_image_url = d.pop("mediumImageUrl", UNSET)

        large_image_url = d.pop("largeImageUrl", UNSET)

        _similar_artist = d.pop("similarArtist", UNSET)
        similar_artist: list[ArtistID3] | Unset = UNSET
        if _similar_artist is not UNSET:
            similar_artist = []
            for similar_artist_item_data in _similar_artist:
                similar_artist_item = ArtistID3.from_dict(similar_artist_item_data)

                similar_artist.append(similar_artist_item)

        artist_info_2 = cls(
            biography=biography,
            music_brainz_id=music_brainz_id,
            last_fm_url=last_fm_url,
            small_image_url=small_image_url,
            medium_image_url=medium_image_url,
            large_image_url=large_image_url,
            similar_artist=similar_artist,
        )

        artist_info_2.additional_properties = d
        return artist_info_2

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
