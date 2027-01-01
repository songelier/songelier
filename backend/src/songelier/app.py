"""The FastAPI app: the JSON API under /api, plus the built SPA when configured."""

import logging
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from starlette.types import ASGIApp

from songelier import subsonic
from songelier.api.browser import BrowserProtections
from songelier.api.errors import answer_domain_errors
from songelier.api.routes import add_routes
from songelier.jobs import Worker
from songelier.logs import keep_logins_out
from songelier.mail import Mailer
from songelier.migration.watched import Watcher
from songelier.music import covers
from songelier.music.discover import SOURCES_GROUP, Discover, MakeSource, Source
from songelier.music.discover.jamendo import JamendoSource
from songelier.music.discover.samples import SampleSource
from songelier.music.discover.web import web_open
from songelier.people import api_keys
from songelier.people.vault import Vault
from songelier.settings import Settings
from songelier.storage import backup
from songelier.storage.db import create_db_engine, upgrade_schema
from songelier.storage.files import Storage

log = logging.getLogger(__name__)

# The most a request may send, uploads aside: room for the ids of every song
# in a large Collection.
MAX_REQUEST_BYTES = 1_000_000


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
            engine,
            app.state.storage,
            inline=settings.run_jobs_inline,
            discover=app.state.discover,
        )
        app.state.worker.start()
        app.state.mailer = Mailer(settings)
        nightly = (
            backup.NightlyBackup(settings, engine, app.state.storage.transcode_cache)
            if settings.nightly_backup
            else None
        )
        if nightly:
            nightly.start()
        # Tests look when they choose, with jobs that run at once.
        watcher = (
            Watcher(engine, app.state.worker, settings.watch_every)
            if settings.watched_folder and not settings.run_jobs_inline
            else None
        )
        if watcher:
            watcher.start()
        yield
        if watcher:
            watcher.stop()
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
    # Without the search there is nothing that could fetch from outside.
    app.state.covers = (
        covers.CoverFinder(covers.web_fetch(covers.user_agent(settings.lookup_contact)))
        if settings.cover_search
        else None
    )
    app.state.discover = Discover(discover_sources(settings))
    add_routes(app, settings)
    app.include_router(subsonic.router)
    if settings.static_dir is not None:
        _serve_spa(app, settings.static_dir)
    return app


def discover_sources(
    settings: Settings,
    installed: Callable[[], Iterable[EntryPoint]] = lambda: entry_points(
        group=SOURCES_GROUP
    ),
) -> list[Source]:
    """Where Discover finds music: each source that is set up, Jamendo's and
    those of other installed packages (ADR-0014). In development, where the
    server has no web app of its own to serve, made-up Albums stand in when
    there is none."""
    open_url = web_open(covers.user_agent(settings.lookup_contact))
    sources: list[Source] = []
    if settings.jamendo_client_id:
        sources.append(JamendoSource(settings.jamendo_client_id, open_url))
    for entry in installed():
        # One that can't start stops the app, rather than going missing.
        make: MakeSource = entry.load()
        if (source := make(open_url)) is not None:
            if source.key in {known.key for known in sources}:
                raise ValueError(f"Two Discover sources are called {source.key!r}.")
            log.info("Discover also finds music on %s", source.name)
            sources.append(source)
    if not sources and settings.static_dir is None:
        sources.append(SampleSource())
    return sources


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
