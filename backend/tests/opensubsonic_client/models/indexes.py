from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.artist import Artist
    from ..models.child import Child
    from ..models.index import Index


T = TypeVar("T", bound="Indexes")


@_attrs_define
class Indexes:
    """Artist list.

    Attributes:
        ignored_articles (str): The ignored articles
        last_modified (int): Last time the index was modified in milliseconds after January 1, 1970 UTC
        shortcut (list[Artist] | Unset): Shortcut
        child (list[Child] | Unset): Array of children
        index (list[Index] | Unset): Indexed artists
    """

    ignored_articles: str
    last_modified: int
    shortcut: list[Artist] | Unset = UNSET
    child: list[Child] | Unset = UNSET
    index: list[Index] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ignored_articles = self.ignored_articles

        last_modified = self.last_modified

        shortcut: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.shortcut, Unset):
            shortcut = []
            for shortcut_item_data in self.shortcut:
                shortcut_item = shortcut_item_data.to_dict()
                shortcut.append(shortcut_item)

        child: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.child, Unset):
            child = []
            for child_item_data in self.child:
                child_item = child_item_data.to_dict()
                child.append(child_item)

        index: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.index, Unset):
            index = []
            for index_item_data in self.index:
                index_item = index_item_data.to_dict()
                index.append(index_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ignoredArticles": ignored_articles,
                "lastModified": last_modified,
            }
        )
        if shortcut is not UNSET:
            field_dict["shortcut"] = shortcut
        if child is not UNSET:
            field_dict["child"] = child
        if index is not UNSET:
            field_dict["index"] = index

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.artist import Artist  # noqa: PLC0415
        from ..models.child import Child  # noqa: PLC0415
        from ..models.index import Index  # noqa: PLC0415

        d = dict(src_dict)
        ignored_articles = d.pop("ignoredArticles")

        last_modified = d.pop("lastModified")

        _shortcut = d.pop("shortcut", UNSET)
        shortcut: list[Artist] | Unset = UNSET
        if _shortcut is not UNSET:
            shortcut = []
            for shortcut_item_data in _shortcut:
                shortcut_item = Artist.from_dict(shortcut_item_data)

                shortcut.append(shortcut_item)

        _child = d.pop("child", UNSET)
        child: list[Child] | Unset = UNSET
        if _child is not UNSET:
            child = []
            for child_item_data in _child:
                child_item = Child.from_dict(child_item_data)

                child.append(child_item)

        _index = d.pop("index", UNSET)
        index: list[Index] | Unset = UNSET
        if _index is not UNSET:
            index = []
            for index_item_data in _index:
                index_item = Index.from_dict(index_item_data)

                index.append(index_item)

        indexes = cls(
            ignored_articles=ignored_articles,
            last_modified=last_modified,
            shortcut=shortcut,
            child=child,
            index=index,
        )

        indexes.additional_properties = d
        return indexes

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
