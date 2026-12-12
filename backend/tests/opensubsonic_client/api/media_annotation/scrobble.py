from http import HTTPStatus
from typing import Any

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.subsonic_response import SubsonicResponse
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    id: str,
    time: int | Unset = UNSET,
    submission: bool | Unset = True,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["id"] = id

    params["time"] = time

    params["submission"] = submission

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/rest/scrobble",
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
    id: str,
    time: int | Unset = UNSET,
    submission: bool | Unset = True,
) -> Response[SubsonicResponse]:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Args:
        id (str):
        time (int | Unset):
        submission (bool | Unset):  Default: True.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicResponse]
    """

    kwargs = _get_kwargs(
        id=id,
        time=time,
        submission=submission,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    time: int | Unset = UNSET,
    submission: bool | Unset = True,
) -> SubsonicResponse | None:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Args:
        id (str):
        time (int | Unset):
        submission (bool | Unset):  Default: True.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        SubsonicResponse
    """

    return sync_detailed(
        client=client,
        id=id,
        time=time,
        submission=submission,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    time: int | Unset = UNSET,
    submission: bool | Unset = True,
) -> Response[SubsonicResponse]:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Args:
        id (str):
        time (int | Unset):
        submission (bool | Unset):  Default: True.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[SubsonicResponse]
    """

    kwargs = _get_kwargs(
        id=id,
        time=time,
        submission=submission,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    id: str,
    time: int | Unset = UNSET,
    submission: bool | Unset = True,
) -> SubsonicResponse | None:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Args:
        id (str):
        time (int | Unset):
        submission (bool | Unset):  Default: True.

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
            time=time,
            submission=submission,
        )
    ).parsed
