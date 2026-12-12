from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.subsonic_success_response_status import SubsonicSuccessResponseStatus

if TYPE_CHECKING:
    from ..models.music_folders import MusicFolders


T = TypeVar("T", bound="GetMusicFoldersSuccessResponse")


@_attrs_define
class GetMusicFoldersSuccessResponse:
    """
    Attributes:
        version (str): The server supported Subsonic API version.
        type_ (str): The server actual name. [Ex: Navidrome or gonic]
        server_version (str): The server version.
        open_subsonic (bool): Must return true if the server support OpenSubsonic API v1
        status (SubsonicSuccessResponseStatus): The command result. `ok`
        music_folders (MusicFolders): MusicFolders.
    """

    version: str
    type_: str
    server_version: str
    open_subsonic: bool
    status: SubsonicSuccessResponseStatus
    music_folders: MusicFolders
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        version = self.version

        type_ = self.type_

        server_version = self.server_version

        open_subsonic = self.open_subsonic

        status = self.status.value

        music_folders = self.music_folders.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "version": version,
                "type": type_,
                "serverVersion": server_version,
                "openSubsonic": open_subsonic,
                "status": status,
                "musicFolders": music_folders,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.music_folders import MusicFolders  # noqa: PLC0415

        d = dict(src_dict)
        version = d.pop("version")

        type_ = d.pop("type")

        server_version = d.pop("serverVersion")

        open_subsonic = d.pop("openSubsonic")

        status = SubsonicSuccessResponseStatus(d.pop("status"))

        music_folders = MusicFolders.from_dict(d.pop("musicFolders"))

        get_music_folders_success_response = cls(
            version=version,
            type_=type_,
            server_version=server_version,
            open_subsonic=open_subsonic,
            status=status,
            music_folders=music_folders,
        )

        get_music_folders_success_response.additional_properties = d
        return get_music_folders_success_response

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
