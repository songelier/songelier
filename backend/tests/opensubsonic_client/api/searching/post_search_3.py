from http import HTTPStatus
from typing import Any, cast

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.post_search_3_body import PostSearch3Body
from ...models.search_3_response import Search3Response
from ...types import Response


def _get_kwargs(
    *,
    body: PostSearch3Body,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/rest/search3",
    }

    _kwargs["data"] = body.to_dict()
    headers["Content-Type"] = "application/x-www-form-urlencoded"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Any | Search3Response | None:
    if response.status_code == 200:
        response_200 = Search3Response.from_dict(response.json())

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
) -> Response[Any | Search3Response]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostSearch3Body,
) -> Response[Any | Search3Response]:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostSearch3Body):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | Search3Response]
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
    body: PostSearch3Body,
) -> Any | Search3Response | None:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostSearch3Body):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | Search3Response
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: PostSearch3Body,
) -> Response[Any | Search3Response]:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostSearch3Body):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | Search3Response]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: PostSearch3Body,
) -> Any | Search3Response | None:
    """Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result. (v3)

     Returns albums, artists and songs matching the given search criteria. Supports paging through the
    result.

    Music is organized according to ID3 tags.

    Requires OpenSubsonic extension name `formPost` (As returned by `getOpenSubsonicExtensions`)

    Args:
        body (PostSearch3Body):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | Search3Response
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
