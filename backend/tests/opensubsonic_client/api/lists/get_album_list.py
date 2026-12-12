from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.album_list_type import AlbumListType
from ...models.get_album_list_response import GetAlbumListResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    type_: AlbumListType,
    size: int | Unset = 10,
    offset: int | Unset = 0,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    genre: str | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_type_ = type_.value
    params["type"] = json_type_

    params["size"] = size

    params["offset"] = offset

    params["fromYear"] = from_year

    params["toYear"] = to_year

    params["genre"] = genre

    params["musicFolderId"] = music_folder_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/getAlbumList",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> GetAlbumListResponse | None:
    if response.status_code == 200:
        response_200 = GetAlbumListResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[GetAlbumListResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    type_: AlbumListType,
    size: int | Unset = 10,
    offset: int | Unset = 0,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    genre: str | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetAlbumListResponse]:
    """Returns a list of random, newest, highest rated etc. albums.

     Returns a list of random, newest, highest rated etc. albums. Similar to the album lists on the home
    page of the Subsonic web interface.

    Args:
        type_ (AlbumListType): The list type. Must be one of the following: random, newest,
            highest, frequent, recent. Since 1.8.0 you can also use alphabeticalByName or
            alphabeticalByArtist to page through all albums alphabetically, and starred to retrieve
            starred albums. Since 1.10.1 you can use byYear and byGenre to list albums in a given year
            range or genre.
        size (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        from_year (int | Unset):
        to_year (int | Unset):
        genre (str | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetAlbumListResponse]
    """

    kwargs = _get_kwargs(
        type_=type_,
        size=size,
        offset=offset,
        from_year=from_year,
        to_year=to_year,
        genre=genre,
        music_folder_id=music_folder_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    type_: AlbumListType,
    size: int | Unset = 10,
    offset: int | Unset = 0,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    genre: str | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> GetAlbumListResponse | None:
    """Returns a list of random, newest, highest rated etc. albums.

     Returns a list of random, newest, highest rated etc. albums. Similar to the album lists on the home
    page of the Subsonic web interface.

    Args:
        type_ (AlbumListType): The list type. Must be one of the following: random, newest,
            highest, frequent, recent. Since 1.8.0 you can also use alphabeticalByName or
            alphabeticalByArtist to page through all albums alphabetically, and starred to retrieve
            starred albums. Since 1.10.1 you can use byYear and byGenre to list albums in a given year
            range or genre.
        size (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        from_year (int | Unset):
        to_year (int | Unset):
        genre (str | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetAlbumListResponse
    """

    return sync_detailed(
        client=client,
        type_=type_,
        size=size,
        offset=offset,
        from_year=from_year,
        to_year=to_year,
        genre=genre,
        music_folder_id=music_folder_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    type_: AlbumListType,
    size: int | Unset = 10,
    offset: int | Unset = 0,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    genre: str | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> Response[GetAlbumListResponse]:
    """Returns a list of random, newest, highest rated etc. albums.

     Returns a list of random, newest, highest rated etc. albums. Similar to the album lists on the home
    page of the Subsonic web interface.

    Args:
        type_ (AlbumListType): The list type. Must be one of the following: random, newest,
            highest, frequent, recent. Since 1.8.0 you can also use alphabeticalByName or
            alphabeticalByArtist to page through all albums alphabetically, and starred to retrieve
            starred albums. Since 1.10.1 you can use byYear and byGenre to list albums in a given year
            range or genre.
        size (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        from_year (int | Unset):
        to_year (int | Unset):
        genre (str | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[GetAlbumListResponse]
    """

    kwargs = _get_kwargs(
        type_=type_,
        size=size,
        offset=offset,
        from_year=from_year,
        to_year=to_year,
        genre=genre,
        music_folder_id=music_folder_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    type_: AlbumListType,
    size: int | Unset = 10,
    offset: int | Unset = 0,
    from_year: int | Unset = UNSET,
    to_year: int | Unset = UNSET,
    genre: str | Unset = UNSET,
    music_folder_id: str | Unset = UNSET,
) -> GetAlbumListResponse | None:
    """Returns a list of random, newest, highest rated etc. albums.

     Returns a list of random, newest, highest rated etc. albums. Similar to the album lists on the home
    page of the Subsonic web interface.

    Args:
        type_ (AlbumListType): The list type. Must be one of the following: random, newest,
            highest, frequent, recent. Since 1.8.0 you can also use alphabeticalByName or
            alphabeticalByArtist to page through all albums alphabetically, and starred to retrieve
            starred albums. Since 1.10.1 you can use byYear and byGenre to list albums in a given year
            range or genre.
        size (int | Unset):  Default: 10.
        offset (int | Unset):  Default: 0.
        from_year (int | Unset):
        to_year (int | Unset):
        genre (str | Unset):
        music_folder_id (str | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        GetAlbumListResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            type_=type_,
            size=size,
            offset=offset,
            from_year=from_year,
            to_year=to_year,
            genre=genre,
            music_folder_id=music_folder_id,
        )
    ).parsed
