from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.get_starred_response import GetStarredResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    music_folder_id: str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["musicFolderId"] = music_folder_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/getStarred",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> GetStarredResponse | None:
    if response.status_code == 200:
        response_200 = GetStarredResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[GetStarredResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetStarredResponse]:
    """Returns starred songs, albums and artists.

     Returns starred songs, albums and artists.

    Args:
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetStarredResponse]
    """

    kwargs = _get_kwargs(
        music_folder_id=music_folder_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    music_folder_id: str | Unset = UNSET,
) -> GetStarredResponse | None:
    """Returns starred songs, albums and artists.

     Returns starred songs, albums and artists.

    Args:
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetStarredResponse
    """

    return sync_detailed(
        client=client,
        music_folder_id=music_folder_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetStarredResponse]:
    """Returns starred songs, albums and artists.

     Returns starred songs, albums and artists.

    Args:
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetStarredResponse]
    """

    kwargs = _get_kwargs(
        music_folder_id=music_folder_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    music_folder_id: str | Unset = UNSET,
) -> GetStarredResponse | None:
    """Returns starred songs, albums and artists.

     Returns starred songs, albums and artists.

    Args:
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetStarredResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            music_folder_id=music_folder_id,
        )
    ).parsed
