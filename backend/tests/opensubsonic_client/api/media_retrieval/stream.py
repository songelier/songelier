from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.subsonic_failure_response import SubsonicFailureResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    id: str,
    max_bit_rate: int | Unset = UNSET,
    format_: str | Unset = UNSET,
    time_offset: int | Unset = UNSET,
    size: str | Unset = UNSET,
    estimate_content_length: bool | Unset = False,
    converted: bool | Unset = False,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["id"] = id

    params["maxBitRate"] = max_bit_rate

    params["format"] = format_

    params["timeOffset"] = time_offset

    params["size"] = size

    params["estimateContentLength"] = estimate_content_length

    params["converted"] = converted

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/stream",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> SubsonicFailureResponse | None:
    if response.status_code == 200:
        response_200 = SubsonicFailureResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[SubsonicFailureResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    max_bit_rate: int | Unset = UNSET,
    format_: str | Unset = UNSET,
    time_offset: int | Unset = UNSET,
    size: str | Unset = UNSET,
    estimate_content_length: bool | Unset = False,
    converted: bool | Unset = False,
) -> Response[SubsonicFailureResponse]:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server support the Transcode Offet extension, then it must accept the timeOffset parameter
    for music too.

    Args:
        id (str):
        max_bit_rate (int | Unset):
        format_ (str | Unset):
        time_offset (int | Unset):
        size (str | Unset):
        estimate_content_length (bool | Unset):  Default: False.
        converted (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicFailureResponse]
    """

    kwargs = _get_kwargs(
        id=id,
        max_bit_rate=max_bit_rate,
        format_=format_,
        time_offset=time_offset,
        size=size,
        estimate_content_length=estimate_content_length,
        converted=converted,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    max_bit_rate: int | Unset = UNSET,
    format_: str | Unset = UNSET,
    time_offset: int | Unset = UNSET,
    size: str | Unset = UNSET,
    estimate_content_length: bool | Unset = False,
    converted: bool | Unset = False,
) -> SubsonicFailureResponse | None:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server support the Transcode Offet extension, then it must accept the timeOffset parameter
    for music too.

    Args:
        id (str):
        max_bit_rate (int | Unset):
        format_ (str | Unset):
        time_offset (int | Unset):
        size (str | Unset):
        estimate_content_length (bool | Unset):  Default: False.
        converted (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicFailureResponse
    """

    return sync_detailed(
        client=client,
        id=id,
        max_bit_rate=max_bit_rate,
        format_=format_,
        time_offset=time_offset,
        size=size,
        estimate_content_length=estimate_content_length,
        converted=converted,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    max_bit_rate: int | Unset = UNSET,
    format_: str | Unset = UNSET,
    time_offset: int | Unset = UNSET,
    size: str | Unset = UNSET,
    estimate_content_length: bool | Unset = False,
    converted: bool | Unset = False,
) -> Response[SubsonicFailureResponse]:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server support the Transcode Offet extension, then it must accept the timeOffset parameter
    for music too.

    Args:
        id (str):
        max_bit_rate (int | Unset):
        format_ (str | Unset):
        time_offset (int | Unset):
        size (str | Unset):
        estimate_content_length (bool | Unset):  Default: False.
        converted (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicFailureResponse]
    """

    kwargs = _get_kwargs(
        id=id,
        max_bit_rate=max_bit_rate,
        format_=format_,
        time_offset=time_offset,
        size=size,
        estimate_content_length=estimate_content_length,
        converted=converted,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    max_bit_rate: int | Unset = UNSET,
    format_: str | Unset = UNSET,
    time_offset: int | Unset = UNSET,
    size: str | Unset = UNSET,
    estimate_content_length: bool | Unset = False,
    converted: bool | Unset = False,
) -> SubsonicFailureResponse | None:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server support the Transcode Offet extension, then it must accept the timeOffset parameter
    for music too.

    Args:
        id (str):
        max_bit_rate (int | Unset):
        format_ (str | Unset):
        time_offset (int | Unset):
        size (str | Unset):
        estimate_content_length (bool | Unset):  Default: False.
        converted (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicFailureResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            id=id,
            max_bit_rate=max_bit_rate,
            format_=format_,
            time_offset=time_offset,
            size=size,
            estimate_content_length=estimate_content_length,
            converted=converted,
        )
    ).parsed
