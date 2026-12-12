from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="User")


@_attrs_define
class User:
    """user.

    Attributes:
        username (str): Username
        scrobbling_enabled (bool): Scrobbling enabled
        admin_role (bool): Whether the user is an admin
        settings_role (bool): Whether the user is can edit settings
        download_role (bool): Whether the user can download
        upload_role (bool): Whether the user can upload
        playlist_role (bool): Whether the user can create playlists
        cover_art_role (bool): Whether the user can get cover art
        comment_role (bool): Whether the user can create comments
        podcast_role (bool): Whether the user can create/refresh podcasts
        stream_role (bool): Whether the user can stream
        jukebox_role (bool): Whether the user can control the jukebox
        share_role (bool): Whether the user can create a stream
        video_conversion_role (bool): Whether the user can convert videos
        max_bit_rate (int | Unset):
        avatar_last_changed (datetime.datetime | Unset): Last time the avatar was changed [ISO 8601]
        folder (list[int] | Unset): Folder ID(s)
    """

    username: str
    scrobbling_enabled: bool
    admin_role: bool
    settings_role: bool
    download_role: bool
    upload_role: bool
    playlist_role: bool
    cover_art_role: bool
    comment_role: bool
    podcast_role: bool
    stream_role: bool
    jukebox_role: bool
    share_role: bool
    video_conversion_role: bool
    max_bit_rate: int | Unset = UNSET
    avatar_last_changed: datetime.datetime | Unset = UNSET
    folder: list[int] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        username = self.username

        scrobbling_enabled = self.scrobbling_enabled

        admin_role = self.admin_role

        settings_role = self.settings_role

        download_role = self.download_role

        upload_role = self.upload_role

        playlist_role = self.playlist_role

        cover_art_role = self.cover_art_role

        comment_role = self.comment_role

        podcast_role = self.podcast_role

        stream_role = self.stream_role

        jukebox_role = self.jukebox_role

        share_role = self.share_role

        video_conversion_role = self.video_conversion_role

        max_bit_rate = self.max_bit_rate

        avatar_last_changed: str | Unset = UNSET
        if not isinstance(self.avatar_last_changed, Unset):
            avatar_last_changed = self.avatar_last_changed.isoformat()

        folder: list[int] | Unset = UNSET
        if not isinstance(self.folder, Unset):
            folder = self.folder

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "username": username,
                "scrobblingEnabled": scrobbling_enabled,
                "adminRole": admin_role,
                "settingsRole": settings_role,
                "downloadRole": download_role,
                "uploadRole": upload_role,
                "playlistRole": playlist_role,
                "coverArtRole": cover_art_role,
                "commentRole": comment_role,
                "podcastRole": podcast_role,
                "streamRole": stream_role,
                "jukeboxRole": jukebox_role,
                "shareRole": share_role,
                "videoConversionRole": video_conversion_role,
            }
        )
        if max_bit_rate is not UNSET:
            field_dict["maxBitRate"] = max_bit_rate
        if avatar_last_changed is not UNSET:
            field_dict["avatarLastChanged"] = avatar_last_changed
        if folder is not UNSET:
            field_dict["folder"] = folder

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        username = d.pop("username")

        scrobbling_enabled = d.pop("scrobblingEnabled")

        admin_role = d.pop("adminRole")

        settings_role = d.pop("settingsRole")

        download_role = d.pop("downloadRole")

        upload_role = d.pop("uploadRole")

        playlist_role = d.pop("playlistRole")

        cover_art_role = d.pop("coverArtRole")

        comment_role = d.pop("commentRole")

        podcast_role = d.pop("podcastRole")

        stream_role = d.pop("streamRole")

        jukebox_role = d.pop("jukeboxRole")

        share_role = d.pop("shareRole")

        video_conversion_role = d.pop("videoConversionRole")

        max_bit_rate = d.pop("maxBitRate", UNSET)

        _avatar_last_changed = d.pop("avatarLastChanged", UNSET)
        avatar_last_changed: datetime.datetime | Unset
        if isinstance(_avatar_last_changed, Unset):
            avatar_last_changed = UNSET
        else:
            avatar_last_changed = datetime.datetime.fromisoformat(_avatar_last_changed)

        folder = cast(list[int], d.pop("folder", UNSET))

        user = cls(
            username=username,
            scrobbling_enabled=scrobbling_enabled,
            admin_role=admin_role,
            settings_role=settings_role,
            download_role=download_role,
            upload_role=upload_role,
            playlist_role=playlist_role,
            cover_art_role=cover_art_role,
            comment_role=comment_role,
            podcast_role=podcast_role,
            stream_role=stream_role,
            jukebox_role=jukebox_role,
            share_role=share_role,
            video_conversion_role=video_conversion_role,
            max_bit_rate=max_bit_rate,
            avatar_last_changed=avatar_last_changed,
            folder=folder,
        )

        user.additional_properties = d
        return user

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
