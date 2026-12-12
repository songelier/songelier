from http import HTTPStatus
from typing import Any, cast

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.post_stream_body import PostStreamBody
from ...models.subsonic_failure_response import SubsonicFailureResponse
from ...types import Response


def _get_kwargs(
    *,
    body: PostStreamBody,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/rest/stream",
    }

    _kwargs["data"] = body.to_dict()
    headers["Content-Type"] = "application/x-www-form-urlencoded"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Any | SubsonicFailureResponse | None:
    if response.status_code == 200:
        response_200 = SubsonicFailureResponse.from_dict(response.json())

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
) -> Response[Any | SubsonicFailureResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostStreamBody,
) -> Response[Any | SubsonicFailureResponse]:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server supports the Transcode Offset extension, then it must accept the timeOffset parameter
    for music too.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostStreamBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | SubsonicFailureResponse]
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
    body: PostStreamBody,
) -> Any | SubsonicFailureResponse | None:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server supports the Transcode Offset extension, then it must accept the timeOffset parameter
    for music too.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostStreamBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | SubsonicFailureResponse
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostStreamBody,
) -> Response[Any | SubsonicFailureResponse]:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server supports the Transcode Offset extension, then it must accept the timeOffset parameter
    for music too.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostStreamBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | SubsonicFailureResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: PostStreamBody,
) -> Any | SubsonicFailureResponse | None:
    """Streams a given media file.

     Streams a given media file.

    OpenSubsonic servers must not count access to this endpoint as a play and increase playcount.
    Clients can use the Scrobble endpoint to indicate that a media is played ensuring proper data in all
    cases.

    If the server supports the Transcode Offset extension, then it must accept the timeOffset parameter
    for music too.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostStreamBody):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | SubsonicFailureResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
