from http import HTTPStatus
from typing import Any, cast

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.get_open_subsonic_extensions_response import (
    GetOpenSubsonicExtensionsResponse,
)
from ...models.post_get_open_subsonic_extensions_body import (
    PostGetOpenSubsonicExtensionsBody,
)
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    body: PostGetOpenSubsonicExtensionsBody | Unset = UNSET,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/rest/getOpenSubsonicExtensions",
    }

    if not isinstance(body, Unset):
        _kwargs["data"] = body.to_dict()
    headers["Content-Type"] = "application/x-www-form-urlencoded"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Any | GetOpenSubsonicExtensionsResponse | None:
    if response.status_code == 200:
        response_200 = GetOpenSubsonicExtensionsResponse.from_dict(response.json())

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
) -> Response[Any | GetOpenSubsonicExtensionsResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostGetOpenSubsonicExtensionsBody | Unset = UNSET,
) -> Response[Any | GetOpenSubsonicExtensionsResponse]:
    """List the OpenSubsonic extensions supported by this server.

     List the OpenSubsonic extensions supported by this server.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostGetOpenSubsonicExtensionsBody | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | GetOpenSubsonicExtensionsResponse]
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
    body: PostGetOpenSubsonicExtensionsBody | Unset = UNSET,
) -> Any | GetOpenSubsonicExtensionsResponse | None:
    """List the OpenSubsonic extensions supported by this server.

     List the OpenSubsonic extensions supported by this server.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostGetOpenSubsonicExtensionsBody | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | GetOpenSubsonicExtensionsResponse
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostGetOpenSubsonicExtensionsBody | Unset = UNSET,
) -> Response[Any | GetOpenSubsonicExtensionsResponse]:
    """List the OpenSubsonic extensions supported by this server.

     List the OpenSubsonic extensions supported by this server.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostGetOpenSubsonicExtensionsBody | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | GetOpenSubsonicExtensionsResponse]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: PostGetOpenSubsonicExtensionsBody | Unset = UNSET,
) -> Any | GetOpenSubsonicExtensionsResponse | None:
    """List the OpenSubsonic extensions supported by this server.

     List the OpenSubsonic extensions supported by this server.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostGetOpenSubsonicExtensionsBody | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | GetOpenSubsonicExtensionsResponse
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
