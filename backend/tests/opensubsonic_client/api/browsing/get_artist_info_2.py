from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.get_artist_info_2_response import GetArtistInfo2Response
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    id: str,
    count: int | Unset = 20,
    include_not_present: bool | Unset = False,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["id"] = id

    params["count"] = count

    params["includeNotPresent"] = include_not_present

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/getArtistInfo2",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> GetArtistInfo2Response | None:
    if response.status_code == 200:
        response_200 = GetArtistInfo2Response.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[GetArtistInfo2Response]:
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
    count: int | Unset = 20,
    include_not_present: bool | Unset = False,
) -> Response[GetArtistInfo2Response]:
    """Returns artist info (v2).

     Similar to `getArtistInfo`, but organizes music according to ID3 tags.

    Args:
        id (str):
        count (int | Unset):  Default: 20.
        include_not_present (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetArtistInfo2Response]
    """

    kwargs = _get_kwargs(
        id=id,
        count=count,
        include_not_present=include_not_present,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    count: int | Unset = 20,
    include_not_present: bool | Unset = False,
) -> GetArtistInfo2Response | None:
    """Returns artist info (v2).

     Similar to `getArtistInfo`, but organizes music according to ID3 tags.

    Args:
        id (str):
        count (int | Unset):  Default: 20.
        include_not_present (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetArtistInfo2Response
    """

    return sync_detailed(
        client=client,
        id=id,
        count=count,
        include_not_present=include_not_present,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    count: int | Unset = 20,
    include_not_present: bool | Unset = False,
) -> Response[GetArtistInfo2Response]:
    """Returns artist info (v2).

     Similar to `getArtistInfo`, but organizes music according to ID3 tags.

    Args:
        id (str):
        count (int | Unset):  Default: 20.
        include_not_present (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetArtistInfo2Response]
    """

    kwargs = _get_kwargs(
        id=id,
        count=count,
        include_not_present=include_not_present,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    count: int | Unset = 20,
    include_not_present: bool | Unset = False,
) -> GetArtistInfo2Response | None:
    """Returns artist info (v2).

     Similar to `getArtistInfo`, but organizes music according to ID3 tags.

    Args:
        id (str):
        count (int | Unset):  Default: 20.
        include_not_present (bool | Unset):  Default: False.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetArtistInfo2Response
    """

    return (
        await asyncio_detailed(
            client=client,
            id=id,
            count=count,
            include_not_present=include_not_present,
        )
    ).parsed
