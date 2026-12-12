from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.child import Child


T = TypeVar("T", bound="PlaylistWithSongs")


@_attrs_define
class PlaylistWithSongs:
    """
    Attributes:
        id (str): Id of the playlist
        name (str): Name of the playlist
        song_count (int): number of songs
        duration (int): Playlist duration in seconds
        created (datetime.datetime): Creation date [ISO 8601]
        changed (datetime.datetime): Last changed date [ISO 8601]
        comment (str | Unset): A comment
        owner (str | Unset): Owner of the playlist
        public (bool | Unset): Is the playlist public
        cover_art (str | Unset): A cover Art Id
        allowed_user (list[str] | Unset): A list of allowed usernames
        readonly (bool | Unset): [OS] If true the playlist cannot be edited by the current user
        valid_until (datetime.datetime | Unset): [OS] Date the playlist contents are considered valid until [ISO 8601].
            Empty or absent means no caching guarantee.
        entry (list[Child] | Unset): The list of songs
    """

    id: str
    name: str
    song_count: int
    duration: int
    created: datetime.datetime
    changed: datetime.datetime
    comment: str | Unset = UNSET
    owner: str | Unset = UNSET
    public: bool | Unset = UNSET
    cover_art: str | Unset = UNSET
    allowed_user: list[str] | Unset = UNSET
    readonly: bool | Unset = UNSET
    valid_until: datetime.datetime | Unset = UNSET
    entry: list[Child] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        song_count = self.song_count

        duration = self.duration

        created = self.created.isoformat()

        changed = self.changed.isoformat()

        comment = self.comment

        owner = self.owner

        public = self.public

        cover_art = self.cover_art

        allowed_user: list[str] | Unset = UNSET
        if not isinstance(self.allowed_user, Unset):
            allowed_user = self.allowed_user

        readonly = self.readonly

        valid_until: str | Unset = UNSET
        if not isinstance(self.valid_until, Unset):
            valid_until = self.valid_until.isoformat()

        entry: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.entry, Unset):
            entry = []
            for entry_item_data in self.entry:
                entry_item = entry_item_data.to_dict()
                entry.append(entry_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
                "songCount": song_count,
                "duration": duration,
                "created": created,
                "changed": changed,
            }
        )
        if comment is not UNSET:
            field_dict["comment"] = comment
        if owner is not UNSET:
            field_dict["owner"] = owner
        if public is not UNSET:
            field_dict["public"] = public
        if cover_art is not UNSET:
            field_dict["coverArt"] = cover_art
        if allowed_user is not UNSET:
            field_dict["allowedUser"] = allowed_user
        if readonly is not UNSET:
            field_dict["readonly"] = readonly
        if valid_until is not UNSET:
            field_dict["validUntil"] = valid_until
        if entry is not UNSET:
            field_dict["entry"] = entry

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.child import Child  # noqa: PLC0415

        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        song_count = d.pop("songCount")

        duration = d.pop("duration")

        created = datetime.datetime.fromisoformat(d.pop("created"))

        changed = datetime.datetime.fromisoformat(d.pop("changed"))

        comment = d.pop("comment", UNSET)

        owner = d.pop("owner", UNSET)

        public = d.pop("public", UNSET)

        cover_art = d.pop("coverArt", UNSET)

        allowed_user = cast(list[str], d.pop("allowedUser", UNSET))

        readonly = d.pop("readonly", UNSET)

        _valid_until = d.pop("validUntil", UNSET)
        valid_until: datetime.datetime | Unset
        if isinstance(_valid_until, Unset):
            valid_until = UNSET
        else:
            valid_until = datetime.datetime.fromisoformat(_valid_until)

        _entry = d.pop("entry", UNSET)
        entry: list[Child] | Unset = UNSET
        if _entry is not UNSET:
            entry = []
            for entry_item_data in _entry:
                entry_item = Child.from_dict(entry_item_data)

                entry.append(entry_item)

        playlist_with_songs = cls(
            id=id,
            name=name,
            song_count=song_count,
            duration=duration,
            created=created,
            changed=changed,
            comment=comment,
            owner=owner,
            public=public,
            cover_art=cover_art,
            allowed_user=allowed_user,
            readonly=readonly,
            valid_until=valid_until,
            entry=entry,
        )

        playlist_with_songs.additional_properties = d
        return playlist_with_songs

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
