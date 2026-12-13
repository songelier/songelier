"""The FastAPI app: the JSON API under /api, plus the built SPA when configured."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.types import ASGIApp

from songelier import (
    api_keys,
    auth,
    backup,
    covers,
    email_addresses,
    logins,
    member_management,
    migrate,
    migration_upload,
    password_links,
    subsonic,
)
from songelier.api import collection as api_collection
from songelier.api import covers as api_covers
from songelier.api import inbox as api_inbox
from songelier.api import jobs as api_jobs
from songelier.api import library as api_library
from songelier.api import playlists as api_playlists
from songelier.api import tracks as api_tracks
from songelier.api.browser import BrowserProtections
from songelier.api.errors import answer_domain_errors
from songelier.db import create_db_engine, upgrade_schema
from songelier.deps import MailerDep, VaultDep
from songelier.jobs import Worker
from songelier.logs import keep_logins_out
from songelier.mail import Mailer
from songelier.settings import Settings
from songelier.storage import Storage
from songelier.vault import Vault

# The most a request may send, uploads aside: room for the ids of every song
# in a large Collection.
MAX_REQUEST_BYTES = 1_000_000


@auth.public.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class Features(BaseModel):
    # It can mail links into an account, and logging in takes a mailed code.
    mail: bool
    phone_apps: bool  # they need the secret key


@auth.public.get("/features")
def features(mailer: MailerDep, vault: VaultDep) -> Features:
    """What this instance is set up for, for the login page too."""
    return Features(mail=mailer.on, phone_apps=vault.on)


class App(FastAPI):
    """FastAPI with the browser protections around all of it: ordinary
    middleware misses its own answers, such as 413 and 500."""

    def build_middleware_stack(self) -> ASGIApp:
        return BrowserProtections(super().build_middleware_stack(), self.state.settings)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Called with no arguments, settings come from the environment."""
    settings = settings or Settings.from_env()
    keep_logins_out()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings.ensure_dirs()
        engine = create_db_engine(settings)
        upgrade_schema(engine)
        app.state.engine = engine
        app.state.vault = Vault(settings)
        api_keys.encrypt_readable_keys(engine, app.state.vault)
        app.state.storage = Storage(settings)
        app.state.worker = Worker(
            engine, app.state.storage, inline=settings.run_jobs_inline
        )
        app.state.worker.start()
        app.state.mailer = Mailer(settings)
        nightly = (
            backup.NightlyBackup(settings, engine) if settings.nightly_backup else None
        )
        if nightly:
            nightly.start()
        yield
        if nightly:
            nightly.stop()
        app.state.mailer.stop()
        app.state.worker.stop()
        engine.dispose()

    app = App(
        title="Songelier",
        lifespan=lifespan,
        max_body_size=MAX_REQUEST_BYTES,
        openapi_url="/openapi.json" if settings.api_docs else None,
    )
    app.state.settings = settings
    answer_domain_errors(app)
    app.state.covers = covers.CoverFinder(
        covers.web_fetch(covers.user_agent(settings.lookup_contact))
    )
    app.include_router(auth.public)
    app.include_router(auth.protected)
    app.include_router(api_inbox.router)
    app.include_router(api_inbox.uploads, max_body_size=settings.max_import_bytes)
    app.include_router(api_library.router)
    app.include_router(api_tracks.router)
    app.include_router(api_collection.router)
    app.include_router(api_collection.uploads)
    app.include_router(api_jobs.router)
    app.include_router(api_playlists.router)
    app.include_router(member_management.router)
    app.include_router(password_links.router)
    app.include_router(email_addresses.router)
    app.include_router(logins.router)
    app.include_router(api_covers.router)
    app.include_router(migrate.router)
    app.include_router(migrate.uploads, max_body_size=migrate.MAX_LIBRARY_BYTES)
    app.include_router(
        migration_upload.uploads, max_body_size=settings.max_import_bytes
    )
    app.include_router(api_keys.router)
    app.include_router(subsonic.router)
    if settings.static_dir is not None:
        _serve_spa(app, settings.static_dir)
    return app


def _serve_spa(app: FastAPI, static_dir: Path) -> None:
    """Serve the built SPA: real files as-is, every other path gets index.html."""
    root = static_dir.resolve()
    index = root / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path in ("api", "rest") or path.startswith(("api/", "rest/")):
            raise HTTPException(status_code=404)  # unknown API paths are not SPA routes
        candidate = (root / path).resolve()
        if candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        return FileResponse(index)
