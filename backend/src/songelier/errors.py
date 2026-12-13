"""What the domain raises when it can't do what was asked, with a message for the
Member. The web (`api/errors.py`) and the phone API (`subsonic/protocol.py`)
each turn it into an answer of their own.
"""


class DomainError(Exception):
    """Something asked for can't be done."""


class NotFound(DomainError):
    """It isn't there, or isn't this Member's."""


class Refused(DomainError):
    """It is there, but not possible like this."""
