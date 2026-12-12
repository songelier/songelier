from http import HTTPStatus
from typing import Any, cast

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.post_download_body import PostDownloadBody
from ...models.subsonic_failure_response import SubsonicFailureResponse
from ...types import Response


def _get_kwargs(
    *,
    body: PostDownloadBody,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/rest/download",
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
    body: PostDownloadBody,
) -> Response[Any | SubsonicFailureResponse]:
    """Downloads a given media file.

     Downloads a given media file. Similar to stream, but this method returns the original media data
    without transcoding or downsampling.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostDownloadBody):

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
    body: PostDownloadBody,
) -> Any | SubsonicFailureResponse | None:
    """Downloads a given media file.

     Downloads a given media file. Similar to stream, but this method returns the original media data
    without transcoding or downsampling.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostDownloadBody):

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
    body: PostDownloadBody,
) -> Response[Any | SubsonicFailureResponse]:
    """Downloads a given media file.

     Downloads a given media file. Similar to stream, but this method returns the original media data
    without transcoding or downsampling.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostDownloadBody):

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
    body: PostDownloadBody,
) -> Any | SubsonicFailureResponse | None:
    """Downloads a given media file.

     Downloads a given media file. Similar to stream, but this method returns the original media data
    without transcoding or downsampling.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostDownloadBody):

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
