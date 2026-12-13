"""Who makes a request, as far as the domain needs to know. The web's side of it,
with the cookies, is in `api/auth.py`."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Visitor:
    address: str
    user_agent: str | None
    # The tokens that its cookies hold, which can be anything: that of its
    # session, and the one that tells browsers apart (`limits.py`).
    session: str | None = field(repr=False)
    browser: str | None = field(repr=False)
