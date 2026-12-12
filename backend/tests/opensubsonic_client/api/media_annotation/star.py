from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.subsonic_response import SubsonicResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    id: list[str] | Unset = UNSET,
    album_id: list[str] | Unset = UNSET,
    artist_id: list[str] | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_id: list[str] | Unset = UNSET
    if not isinstance(id, Unset):
        json_id = id

    params["id"] = json_id

    json_album_id: list[str] | Unset = UNSET
    if not isinstance(album_id, Unset):
        json_album_id = album_id

    params["albumId"] = json_album_id

    json_artist_id: list[str] | Unset = UNSET
    if not isinstance(artist_id, Unset):
        json_artist_id = artist_id

    params["artistId"] = json_artist_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/star",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> SubsonicResponse | None:
    if response.status_code == 200:
        response_200 = SubsonicResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[SubsonicResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    id: list[str] | Unset = UNSET,
    album_id: list[str] | Unset = UNSET,
    artist_id: list[str] | Unset = UNSET,
) -> Response[SubsonicResponse]:
    """Attaches a star to a song, album or artist.

     Attaches a star to a song, album or artist.

    Args:
        id (list[str] | Unset):
        album_id (list[str] | Unset):
        artist_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicResponse]
    """

    kwargs = _get_kwargs(
        id=id,
        album_id=album_id,
        artist_id=artist_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    id: list[str] | Unset = UNSET,
    album_id: list[str] | Unset = UNSET,
    artist_id: list[str] | Unset = UNSET,
) -> SubsonicResponse | None:
    """Attaches a star to a song, album or artist.

     Attaches a star to a song, album or artist.

    Args:
        id (list[str] | Unset):
        album_id (list[str] | Unset):
        artist_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicResponse
    """

    return sync_detailed(
        client=client,
        id=id,
        album_id=album_id,
        artist_id=artist_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    id: list[str] | Unset = UNSET,
    album_id: list[str] | Unset = UNSET,
    artist_id: list[str] | Unset = UNSET,
) -> Response[SubsonicResponse]:
    """Attaches a star to a song, album or artist.

     Attaches a star to a song, album or artist.

    Args:
        id (list[str] | Unset):
        album_id (list[str] | Unset):
        artist_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicResponse]
    """

    kwargs = _get_kwargs(
        id=id,
        album_id=album_id,
        artist_id=artist_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    id: list[str] | Unset = UNSET,
    album_id: list[str] | Unset = UNSET,
    artist_id: list[str] | Unset = UNSET,
) -> SubsonicResponse | None:
    """Attaches a star to a song, album or artist.

     Attaches a star to a song, album or artist.

    Args:
        id (list[str] | Unset):
        album_id (list[str] | Unset):
        artist_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            id=id,
            album_id=album_id,
            artist_id=artist_id,
        )
    ).parsed
