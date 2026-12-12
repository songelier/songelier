from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.subsonic_response import SubsonicResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    playlist_id: str,
    name: str | Unset = UNSET,
    comment: str | Unset = UNSET,
    public: bool | Unset = UNSET,
    song_id_to_add: list[str] | Unset = UNSET,
    song_index_to_remove: list[int] | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["playlistId"] = playlist_id

    params["name"] = name

    params["comment"] = comment

    params["public"] = public

    json_song_id_to_add: list[str] | Unset = UNSET
    if not isinstance(song_id_to_add, Unset):
        json_song_id_to_add = song_id_to_add

    params["songIdToAdd"] = json_song_id_to_add

    json_song_index_to_remove: list[int] | Unset = UNSET
    if not isinstance(song_index_to_remove, Unset):
        json_song_index_to_remove = song_index_to_remove

    params["songIndexToRemove"] = json_song_index_to_remove

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/updatePlaylist",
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
    playlist_id: str,
    name: str | Unset = UNSET,
    comment: str | Unset = UNSET,
    public: bool | Unset = UNSET,
    song_id_to_add: list[str] | Unset = UNSET,
    song_index_to_remove: list[int] | Unset = UNSET,
) -> Response[SubsonicResponse]:
    """Updates a playlist. Only the owner of a playlist is allowed to update it.

     Updates a playlist. Only the owner of a playlist is allowed to update it.

    Args:
        playlist_id (str):
        name (str | Unset):
        comment (str | Unset):
        public (bool | Unset):
        song_id_to_add (list[str] | Unset):
        song_index_to_remove (list[int] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicResponse]
    """

    kwargs = _get_kwargs(
        playlist_id=playlist_id,
        name=name,
        comment=comment,
        public=public,
        song_id_to_add=song_id_to_add,
        song_index_to_remove=song_index_to_remove,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str,
    name: str | Unset = UNSET,
    comment: str | Unset = UNSET,
    public: bool | Unset = UNSET,
    song_id_to_add: list[str] | Unset = UNSET,
    song_index_to_remove: list[int] | Unset = UNSET,
) -> SubsonicResponse | None:
    """Updates a playlist. Only the owner of a playlist is allowed to update it.

     Updates a playlist. Only the owner of a playlist is allowed to update it.

    Args:
        playlist_id (str):
        name (str | Unset):
        comment (str | Unset):
        public (bool | Unset):
        song_id_to_add (list[str] | Unset):
        song_index_to_remove (list[int] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicResponse
    """

    return sync_detailed(
        client=client,
        playlist_id=playlist_id,
        name=name,
        comment=comment,
        public=public,
        song_id_to_add=song_id_to_add,
        song_index_to_remove=song_index_to_remove,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str,
    name: str | Unset = UNSET,
    comment: str | Unset = UNSET,
    public: bool | Unset = UNSET,
    song_id_to_add: list[str] | Unset = UNSET,
    song_index_to_remove: list[int] | Unset = UNSET,
) -> Response[SubsonicResponse]:
    """Updates a playlist. Only the owner of a playlist is allowed to update it.

     Updates a playlist. Only the owner of a playlist is allowed to update it.

    Args:
        playlist_id (str):
        name (str | Unset):
        comment (str | Unset):
        public (bool | Unset):
        song_id_to_add (list[str] | Unset):
        song_index_to_remove (list[int] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicResponse]
    """

    kwargs = _get_kwargs(
        playlist_id=playlist_id,
        name=name,
        comment=comment,
        public=public,
        song_id_to_add=song_id_to_add,
        song_index_to_remove=song_index_to_remove,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    playlist_id: str,
    name: str | Unset = UNSET,
    comment: str | Unset = UNSET,
    public: bool | Unset = UNSET,
    song_id_to_add: list[str] | Unset = UNSET,
    song_index_to_remove: list[int] | Unset = UNSET,
) -> SubsonicResponse | None:
    """Updates a playlist. Only the owner of a playlist is allowed to update it.

     Updates a playlist. Only the owner of a playlist is allowed to update it.

    Args:
        playlist_id (str):
        name (str | Unset):
        comment (str | Unset):
        public (bool | Unset):
        song_id_to_add (list[str] | Unset):
        song_index_to_remove (list[int] | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            playlist_id=playlist_id,
            name=name,
            comment=comment,
            public=public,
            song_id_to_add=song_id_to_add,
            song_index_to_remove=song_index_to_remove,
        )
    ).parsed
