"""How sources reach the internet. Tests put a fake in its place."""

import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import BinaryIO


class Missing(Exception):
    """There is nothing at that address."""


class Unreachable(Exception):
    """The address can't be reached, or the server there is busy."""


@dataclass
class Answer:
    status: int
    headers: Mapping[str, str]  # names in lower case
    body: BinaryIO  # to read, and close when done

    def read_all(self, limit: int) -> bytes:
        """The whole body, closed after; Unreachable if it is over the limit."""
        with self.body:
            data = self.body.read(limit + 1)
        if len(data) > limit:
            raise Unreachable("The answer is too large.")
        return data


# Open a URL with these request headers. Redirects are followed.
Open = Callable[[str, Mapping[str, str]], Answer]


def web_open(agent: str) -> Open:
    """Open addresses on the internet, naming the app as `agent`."""

    def open_url(url: str, headers: Mapping[str, str]) -> Answer:
        request = urllib.request.Request(url, headers={"User-Agent": agent, **headers})
        try:
            response = urllib.request.urlopen(request, timeout=20)
        except urllib.error.HTTPError as error:
            error.close()
            # Not the URL: it may hold a key.
            if error.code == 404:
                raise Missing(error.code) from None
            raise Unreachable(error.code) from None
        except OSError as error:  # no network, refused, timed out
            raise Unreachable(type(error).__name__) from None
        headers_in = {name.lower(): value for name, value in response.headers.items()}
        return Answer(response.status, headers_in, response)

    return open_url
