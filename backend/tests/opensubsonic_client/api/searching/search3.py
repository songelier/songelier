from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.search_3_response import Search3Response
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    query: str,
    artist_count: int | Unset = 20,
    artist_offset: int | Unset = 0,
    album_count: int | Unset = 20,
    album_offset: int | Unset = 0,
    song_count: int | Unset = 20,
    song_offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["query"] = query

    params["artistCount"] = artist_count

    params["artistOffset"] = artist_offset

    params["albumCount"] = album_count

    params["albumOffset"] = album_offset

    params["songCount"] = song_count

    params["songOffset"] = song_offset

    params["musicFolderId"] = music_folder_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/search3",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Search3Response | None:
    if response.status_code == 200:
        response_200 = Search3Response.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[Search3Response]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    query: str,
    artist_count: int | Unset = 20,
    artist_offset: int | Unset = 0,
    album_count: int | Unset = 20,
    album_offset: int | Unset = 0,
    song_count: int | Unset = 20,
    song_offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> Response[Search3Response]:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Args:
        query (str):
        artist_count (int | Unset):  Default: 20.
        artist_offset (int | Unset):  Default: 0.
        album_count (int | Unset):  Default: 20.
        album_offset (int | Unset):  Default: 0.
        song_count (int | Unset):  Default: 20.
        song_offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Search3Response]
    """

    kwargs = _get_kwargs(
        query=query,
        artist_count=artist_count,
        artist_offset=artist_offset,
        album_count=album_count,
        album_offset=album_offset,
        song_count=song_count,
        song_offset=song_offset,
        music_folder_id=music_folder_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    query: str,
    artist_count: int | Unset = 20,
    artist_offset: int | Unset = 0,
    album_count: int | Unset = 20,
    album_offset: int | Unset = 0,
    song_count: int | Unset = 20,
    song_offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> Search3Response | None:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Args:
        query (str):
        artist_count (int | Unset):  Default: 20.
        artist_offset (int | Unset):  Default: 0.
        album_count (int | Unset):  Default: 20.
        album_offset (int | Unset):  Default: 0.
        song_count (int | Unset):  Default: 20.
        song_offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Search3Response
    """

    return sync_detailed(
        client=client,
        query=query,
        artist_count=artist_count,
        artist_offset=artist_offset,
        album_count=album_count,
        album_offset=album_offset,
        song_count=song_count,
        song_offset=song_offset,
        music_folder_id=music_folder_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    query: str,
    artist_count: int | Unset = 20,
    artist_offset: int | Unset = 0,
    album_count: int | Unset = 20,
    album_offset: int | Unset = 0,
    song_count: int | Unset = 20,
    song_offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> Response[Search3Response]:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Args:
        query (str):
        artist_count (int | Unset):  Default: 20.
        artist_offset (int | Unset):  Default: 0.
        album_count (int | Unset):  Default: 20.
        album_offset (int | Unset):  Default: 0.
        song_count (int | Unset):  Default: 20.
        song_offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Search3Response]
    """

    kwargs = _get_kwargs(
        query=query,
        artist_count=artist_count,
        artist_offset=artist_offset,
        album_count=album_count,
        album_offset=album_offset,
        song_count=song_count,
        song_offset=song_offset,
        music_folder_id=music_folder_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    query: str,
    artist_count: int | Unset = 20,
    artist_offset: int | Unset = 0,
    album_count: int | Unset = 20,
    album_offset: int | Unset = 0,
    song_count: int | Unset = 20,
    song_offset: int | Unset = 0,
    music_folder_id: str | Unset = UNSET,
) -> Search3Response | None:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Args:
        query (str):
        artist_count (int | Unset):  Default: 20.
        artist_offset (int | Unset):  Default: 0.
        album_count (int | Unset):  Default: 20.
        album_offset (int | Unset):  Default: 0.
        song_count (int | Unset):  Default: 20.
        song_offset (int | Unset):  Default: 0.
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Search3Response
    """

    return (
        await asyncio_detailed(
            client=client,
            query=query,
            artist_count=artist_count,
            artist_offset=artist_offset,
            album_count=album_count,
            album_offset=album_offset,
            song_count=song_count,
            song_offset=song_offset,
            music_folder_id=music_folder_id,
        )
    ).parsed
