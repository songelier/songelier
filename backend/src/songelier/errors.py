"""What the domain raises when it can't do what was asked, with a message for the
Member. The web (`api/errors.py`) and the phone API (`subsonic/protocol.py`)
each turn it into an answer of their own.
"""

NO_ROOM = "The server has too little disk space left for this."


class DomainError(Exception):
    """Something asked for can't be done."""


class NotFound(DomainError):
    """It isn't there, or isn't this Member's."""


class Refused(DomainError):
    """It is there, but not possible like this."""


class Conflict(DomainError):
    """It can't be done now, because of something else that goes on or that
    happened meanwhile."""


class NoRoom(DomainError):
    """The server's disk is too full for it."""


class NotLoggedIn(DomainError):
    """Nobody is logged in here, or they didn't show that they may be."""


class NotAllowed(DomainError):
    """It is known who asks, and they may not."""


class TooMany(DomainError):
    """It was tried too often. It may be tried again after this many seconds."""

    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after
