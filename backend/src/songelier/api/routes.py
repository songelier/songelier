"""All routes of the web app's API."""

from fastapi import FastAPI

from songelier.api import (
    api_keys,
    collection,
    covers,
    discover,
    email_addresses,
    inbox,
    instance,
    jobs,
    library,
    logins,
    me,
    members,
    migration,
    password_links,
    playlists,
    session,
    tracks,
)
from songelier.settings import Settings


def add_routes(app: FastAPI, settings: Settings) -> None:
    app.include_router(instance.router)
    app.include_router(session.router)
    app.include_router(me.router)
    app.include_router(inbox.router)
    app.include_router(inbox.uploads, max_body_size=settings.max_import_bytes)
    app.include_router(library.router)
    app.include_router(tracks.router)
    app.include_router(collection.router)
    app.include_router(collection.uploads)
    app.include_router(jobs.router)
    app.include_router(playlists.router)
    app.include_router(members.router)
    app.include_router(password_links.router)
    app.include_router(email_addresses.router)
    app.include_router(logins.router)
    app.include_router(covers.router)
    app.include_router(discover.router)
    app.include_router(migration.router)
    app.include_router(migration.uploads, max_body_size=migration.MAX_LIBRARY_BYTES)
    app.include_router(migration.song_uploads, max_body_size=settings.max_import_bytes)
    app.include_router(api_keys.router)
