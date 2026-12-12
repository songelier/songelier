from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.music_folder import MusicFolder


T = TypeVar("T", bound="MusicFolders")


@_attrs_define
class MusicFolders:
    """MusicFolders.

    Attributes:
        music_folder (list[MusicFolder] | Unset): The folders
    """

    music_folder: list[MusicFolder] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        music_folder: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.music_folder, Unset):
            music_folder = []
            for music_folder_item_data in self.music_folder:
                music_folder_item = music_folder_item_data.to_dict()
                music_folder.append(music_folder_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if music_folder is not UNSET:
            field_dict["musicFolder"] = music_folder

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.music_folder import MusicFolder  # noqa: PLC0415

        d = dict(src_dict)
        _music_folder = d.pop("musicFolder", UNSET)
        music_folder: list[MusicFolder] | Unset = UNSET
        if _music_folder is not UNSET:
            music_folder = []
            for music_folder_item_data in _music_folder:
                music_folder_item = MusicFolder.from_dict(music_folder_item_data)

                music_folder.append(music_folder_item)

        music_folders = cls(
            music_folder=music_folder,
        )

        music_folders.additional_properties = d
        return music_folders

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
