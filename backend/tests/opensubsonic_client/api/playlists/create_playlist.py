from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.create_playlist_response import CreatePlaylistResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    playlist_id: str | Unset = UNSET,
    name: str | Unset = UNSET,
    song_id: list[str] | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["playlistId"] = playlist_id

    params["name"] = name

    json_song_id: list[str] | Unset = UNSET
    if not isinstance(song_id, Unset):
        json_song_id = song_id

    params["songId"] = json_song_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/createPlaylist",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> CreatePlaylistResponse | None:
    if response.status_code == 200:
        response_200 = CreatePlaylistResponse.from_dict(response.json())

        return response_200

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[CreatePlaylistResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str | Unset = UNSET,
    name: str | Unset = UNSET,
    song_id: list[str] | Unset = UNSET,
) -> Response[CreatePlaylistResponse]:
    """Creates (or updates) a playlist.

     Creates (or updates) a playlist.

    Args:
        playlist_id (str | Unset):
        name (str | Unset):
        song_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CreatePlaylistResponse]
    """

    kwargs = _get_kwargs(
        playlist_id=playlist_id,
        name=name,
        song_id=song_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str | Unset = UNSET,
    name: str | Unset = UNSET,
    song_id: list[str] | Unset = UNSET,
) -> CreatePlaylistResponse | None:
    """Creates (or updates) a playlist.

     Creates (or updates) a playlist.

    Args:
        playlist_id (str | Unset):
        name (str | Unset):
        song_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CreatePlaylistResponse
    """

    return sync_detailed(
        client=client,
        playlist_id=playlist_id,
        name=name,
        song_id=song_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str | Unset = UNSET,
    name: str | Unset = UNSET,
    song_id: list[str] | Unset = UNSET,
) -> Response[CreatePlaylistResponse]:
    """Creates (or updates) a playlist.

     Creates (or updates) a playlist.

    Args:
        playlist_id (str | Unset):
        name (str | Unset):
        song_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CreatePlaylistResponse]
    """

    kwargs = _get_kwargs(
        playlist_id=playlist_id,
        name=name,
        song_id=song_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str | Unset = UNSET,
    name: str | Unset = UNSET,
    song_id: list[str] | Unset = UNSET,
) -> CreatePlaylistResponse | None:
    """Creates (or updates) a playlist.

     Creates (or updates) a playlist.

    Args:
        playlist_id (str | Unset):
        name (str | Unset):
        song_id (list[str] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CreatePlaylistResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            playlist_id=playlist_id,
            name=name,
            song_id=song_id,
        )
    ).parsed
