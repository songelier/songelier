"""Keeping logins out of the logs.

Phone apps send their API key, or a token as good as the key, in the address
of every request (ADR-0007), and uvicorn's access log writes whole addresses.
"""

import logging
import re

# "%3F" is a "?" that an app encoded by mistake.
_QUERY = re.compile(r"\?|%3F", re.IGNORECASE)


class _WithoutLogins(logging.Filter):
    """Cuts the query off every address in the access log, except the web
    API's own, which holds nothing secret. Cutting everything else, and not
    only `/rest`, covers addresses typed a little wrong in a phone app."""

    def filter(self, record: logging.LogRecord) -> bool:
        # uvicorn's: client address, method, address, HTTP version, status.
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, address, *rest = record.args
            if not str(address).startswith("/api/"):
                address = _QUERY.split(str(address), maxsplit=1)[0]
            record.args = (client, method, address, *rest)
        return True


_without_logins = _WithoutLogins()


def keep_logins_out() -> None:
    """Filter uvicorn's access log. Called when the app is created, after
    uvicorn has set up its logging, however the server is started."""
    # Adding the same filter again does nothing.
    logging.getLogger("uvicorn.access").addFilter(_without_logins)
