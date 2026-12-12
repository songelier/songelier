from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.get_random_songs_response import GetRandomSongsResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    size: int | Unset = 10,
    genre: str | Unset = UNSET,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["size"] = size

    params["genre"] = genre

    params["fromYear"] = from_year

    params["toYear"] = to_year

    params["musicFolderId"] = music_folder_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/getRandomSongs",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> GetRandomSongsResponse | None:
    if response.status_code == 200:
        response_200 = GetRandomSongsResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[GetRandomSongsResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    size: int | Unset = 10,
    genre: str | Unset = UNSET,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetRandomSongsResponse]:
    """Returns random songs matching the given criteria.

     Returns random songs matching the given criteria.

    Args:
        size (int | Unset):  Default: 10.
        genre (str | Unset):
        from_year (int | Unset):
        to_year (int | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetRandomSongsResponse]
    """

    kwargs = _get_kwargs(
        size=size,
        genre=genre,
        from_year=from_year,
        to_year=to_year,
        music_folder_id=music_folder_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    size: int | Unset = 10,
    genre: str | Unset = UNSET,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> GetRandomSongsResponse | None:
    """Returns random songs matching the given criteria.

     Returns random songs matching the given criteria.

    Args:
        size (int | Unset):  Default: 10.
        genre (str | Unset):
        from_year (int | Unset):
        to_year (int | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetRandomSongsResponse
    """

    return sync_detailed(
        client=client,
        size=size,
        genre=genre,
        from_year=from_year,
        to_year=to_year,
        music_folder_id=music_folder_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    size: int | Unset = 10,
    genre: str | Unset = UNSET,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetRandomSongsResponse]:
    """Returns random songs matching the given criteria.

     Returns random songs matching the given criteria.

    Args:
        size (int | Unset):  Default: 10.
        genre (str | Unset):
        from_year (int | Unset):
        to_year (int | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetRandomSongsResponse]
    """

    kwargs = _get_kwargs(
        size=size,
        genre=genre,
        from_year=from_year,
        to_year=to_year,
        music_folder_id=music_folder_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    size: int | Unset = 10,
    genre: str | Unset = UNSET,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> GetRandomSongsResponse | None:
    """Returns random songs matching the given criteria.

     Returns random songs matching the given criteria.

    Args:
        size (int | Unset):  Default: 10.
        genre (str | Unset):
        from_year (int | Unset):
        to_year (int | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetRandomSongsResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            size=size,
            genre=genre,
            from_year=from_year,
            to_year=to_year,
            music_folder_id=music_folder_id,
        )
    ).parsed
