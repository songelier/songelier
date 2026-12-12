"""The OpenSubsonic API, for phone apps (ADR-0007); see `protocol`. Only the app
itself imports this package: the rest of it knows nothing of phone apps."""

# The methods register themselves when their modules are imported.
from songelier.subsonic import (  # noqa: F401
    browse,
    library,
    media,
    playlists,
    system,
)
from songelier.subsonic.protocol import implemented_methods, router

__all__ = ["implemented_methods", "router"]
