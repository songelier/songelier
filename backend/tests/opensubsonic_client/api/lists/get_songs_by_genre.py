from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.get_songs_by_genre_response import GetSongsByGenreResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    genre: str,
    count: int | Unset = 10,
    offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["genre"] = genre

    params["count"] = count

    params["offset"] = offset

    params["musicFolderId"] = music_folder_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/getSongsByGenre",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> GetSongsByGenreResponse | None:
    if response.status_code == 200:
        response_200 = GetSongsByGenreResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[GetSongsByGenreResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    genre: str,
    count: int | Unset = 10,
    offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetSongsByGenreResponse]:
    """Returns songs in a given genre.

     Returns songs in a given genre.

    Args:
        genre (str):
        count (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetSongsByGenreResponse]
    """

    kwargs = _get_kwargs(
        genre=genre,
        count=count,
        offset=offset,
        music_folder_id=music_folder_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    genre: str,
    count: int | Unset = 10,
    offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> GetSongsByGenreResponse | None:
    """Returns songs in a given genre.

     Returns songs in a given genre.

    Args:
        genre (str):
        count (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetSongsByGenreResponse
    """

    return sync_detailed(
        client=client,
        genre=genre,
        count=count,
        offset=offset,
        music_folder_id=music_folder_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    genre: str,
    count: int | Unset = 10,
    offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetSongsByGenreResponse]:
    """Returns songs in a given genre.

     Returns songs in a given genre.

    Args:
        genre (str):
        count (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetSongsByGenreResponse]
    """

    kwargs = _get_kwargs(
        genre=genre,
        count=count,
        offset=offset,
        music_folder_id=music_folder_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    genre: str,
    count: int | Unset = 10,
    offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> GetSongsByGenreResponse | None:
    """Returns songs in a given genre.

     Returns songs in a given genre.

    Args:
        genre (str):
        count (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetSongsByGenreResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            genre=genre,
            count=count,
            offset=offset,
            music_folder_id=music_folder_id,
        )
    ).parsed
