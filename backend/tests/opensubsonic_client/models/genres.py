from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.genre import Genre


T = TypeVar("T", bound="Genres")


@_attrs_define
class Genres:
    """Genres list.

    Attributes:
        genre (list[Genre] | Unset): List of genre
    """

    genre: list[Genre] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        genre: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.genre, Unset):
            genre = []
            for genre_item_data in self.genre:
                genre_item = genre_item_data.to_dict()
                genre.append(genre_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if genre is not UNSET:
            field_dict["genre"] = genre

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.genre import Genre  # noqa: PLC0415

        d = dict(src_dict)
        _genre = d.pop("genre", UNSET)
        genre: list[Genre] | Unset = UNSET
        if _genre is not UNSET:
            genre = []
            for genre_item_data in _genre:
                genre_item = Genre.from_dict(genre_item_data)

                genre.append(genre_item)

        genres = cls(
            genre=genre,
        )

        genres.additional_properties = d
        return genres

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
