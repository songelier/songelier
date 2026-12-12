from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostStreamBody")


@_attrs_define
class PostStreamBody:
    """
    Attributes:
        id (str): A string which uniquely identifies the file to stream. Obtained by calls to getMusicDirectory.
        max_bit_rate (int | Unset): (Since 1.2.0) If specified, the server will attempt to limit the bitrate to this
            value, in kilobits per second. If set to zero, no limit is imposed.
        format_ (str | Unset): (Since 1.6.0) Specifies the preferred target format (e.g., “mp3” or “flv”) in case there
            are multiple applicable transcodings. Starting with 1.9.0 you can use the special value “raw” to disable
            transcoding.
        time_offset (int | Unset): By default only applicable to video streaming. If specified, start streaming at the
            given offset (in seconds) into the media. The `Transcode Offset` extension enables the parameter to music too.
        size (str | Unset): (Since 1.6.0) Only applicable to video streaming. Requested video size specified as WxH, for
            instance “640x480”.
        estimate_content_length (bool | Unset): (Since 1.8.0). If set to “true”, the Content-Length HTTP header will be
            set to an estimated value for transcoded or downsampled media. Default: False.
        converted (bool | Unset): (Since 1.14.0) Only applicable to video streaming. Servers can optimize videos for
            streaming by converting them to MP4. If a conversion exists for the video in question, then setting this
            parameter to “true” will cause the converted video to be returned instead of the original. Default: False.
    """

    id: str
    max_bit_rate: int | Unset = UNSET
    format_: str | Unset = UNSET
    time_offset: int | Unset = UNSET
    size: str | Unset = UNSET
    estimate_content_length: bool | Unset = False
    converted: bool | Unset = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        max_bit_rate = self.max_bit_rate

        format_ = self.format_

        time_offset = self.time_offset

        size = self.size

        estimate_content_length = self.estimate_content_length

        converted = self.converted

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
            }
        )
        if max_bit_rate is not UNSET:
            field_dict["maxBitRate"] = max_bit_rate
        if format_ is not UNSET:
            field_dict["format"] = format_
        if time_offset is not UNSET:
            field_dict["timeOffset"] = time_offset
        if size is not UNSET:
            field_dict["size"] = size
        if estimate_content_length is not UNSET:
            field_dict["estimateContentLength"] = estimate_content_length
        if converted is not UNSET:
            field_dict["converted"] = converted

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        max_bit_rate = d.pop("maxBitRate", UNSET)

        format_ = d.pop("format", UNSET)

        time_offset = d.pop("timeOffset", UNSET)

        size = d.pop("size", UNSET)

        estimate_content_length = d.pop("estimateContentLength", UNSET)

        converted = d.pop("converted", UNSET)

        post_stream_body = cls(
            id=id,
            max_bit_rate=max_bit_rate,
            format_=format_,
            time_offset=time_offset,
            size=size,
            estimate_content_length=estimate_content_length,
            converted=converted,
        )

        post_stream_body.additional_properties = d
        return post_stream_body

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
