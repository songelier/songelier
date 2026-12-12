from http import HTTPStatus
from typing import Any, cast

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.post_scrobble_body import PostScrobbleBody
from ...models.subsonic_response import SubsonicResponse
from ...types import Response


def _get_kwargs(
    *,
    body: PostScrobbleBody,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/rest/scrobble",
    }

    _kwargs["data"] = body.to_dict()
    headers["Content-Type"] = "application/x-www-form-urlencoded"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Any | SubsonicResponse | None:
    if response.status_code == 200:
        response_200 = SubsonicResponse.from_dict(response.json())

        return response_200

    if response.status_code == 405:
        response_405 = cast(Any, None)
        return response_405

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[Any | SubsonicResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostScrobbleBody,
) -> Response[Any | SubsonicResponse]:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostScrobbleBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | SubsonicResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: PostScrobbleBody,
) -> Any | SubsonicResponse | None:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostScrobbleBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | SubsonicResponse
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostScrobbleBody,
) -> Response[Any | SubsonicResponse]:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostScrobbleBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | SubsonicResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: PostScrobbleBody,
) -> Any | SubsonicResponse | None:
    """Registers the local playback of one or more media files.

     Registers the local playback of one or more media files. Typically used when playing media that is
    cached on the client. This operation includes the following:

    * “Scrobbles” the media files on last.fm if the user has configured his/her last.fm credentials on
    the server.
    * Updates the play count and last played timestamp for the media files. (Since 1.11.0)
    * Makes the media files appear in the “Now playing” page in the web app, and appear in the list of
    songs returned by getNowPlaying (Since 1.11.0)

    Since 1.8.0 you may specify multiple id (and optionally time) parameters to scrobble multiple files.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostScrobbleBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | SubsonicResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
