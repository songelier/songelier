from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.index_id3 import IndexID3


T = TypeVar("T", bound="ArtistsID3")


@_attrs_define
class ArtistsID3:
    """A list of indexed Artists.

    Attributes:
        ignored_articles (str | Unset): List of ignored articles space separated
        index (list[IndexID3] | Unset): Index list
    """

    ignored_articles: str | Unset = UNSET
    index: list[IndexID3] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ignored_articles = self.ignored_articles

        index: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.index, Unset):
            index = []
            for index_item_data in self.index:
                index_item = index_item_data.to_dict()
                index.append(index_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if ignored_articles is not UNSET:
            field_dict["ignoredArticles"] = ignored_articles
        if index is not UNSET:
            field_dict["index"] = index

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.index_id3 import IndexID3  # noqa: PLC0415

        d = dict(src_dict)
        ignored_articles = d.pop("ignoredArticles", UNSET)

        _index = d.pop("index", UNSET)
        index: list[IndexID3] | Unset = UNSET
        if _index is not UNSET:
            index = []
            for index_item_data in _index:
                index_item = IndexID3.from_dict(index_item_data)

                index.append(index_item)

        artists_id3 = cls(
            ignored_articles=ignored_articles,
            index=index,
        )

        artists_id3.additional_properties = d
        return artists_id3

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
