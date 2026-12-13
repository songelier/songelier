"""The HTTP API seam: slow players and conversions don't use up the database."""

from collections.abc import MutableMapping
from typing import Any

import anyio
from conftest import WALK_OF_LIFE, AudioFactory, add_all, library, upload
from fastapi.testclient import TestClient
from sqlalchemy import text

from songelier.settings import Settings
from songelier.storage.db import create_db_engine

Message = MutableMapping[str, Any]


def test_a_song_being_sent_holds_no_database_connection(
    michael: TestClient, make_audio: AudioFactory
) -> None:
    """A phone on a slow line can take minutes. The test client reads whole
    answers at once, so this calls the app with a player that stops reading."""
    upload(michael, make_audio("flac", **WALK_OF_LIFE))
    add_all(michael)
    track_id = library(michael)["tracks"][0]["id"]
    path = f"/api/tracks/{track_id}/stream"
    scope = {
        "type": "http",
        "method": "GET",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "scheme": "https",
        "server": ("testserver", 443),
        "client": ("phone", 1),
        "headers": [
            (b"host", b"testserver"),
            (b"cookie", f"__Host-session={michael.cookies['__Host-session']}".encode()),
        ],
    }
    pool = michael.app.state.engine.pool  # type: ignore[attr-defined]

    async def connections_while_sending() -> int:
        sending, finish = anyio.Event(), anyio.Event()

        async def receive() -> Message:
            await finish.wait()
            return {"type": "http.disconnect"}

        async def send(message: Message) -> None:
            if message["type"] == "http.response.body":
                sending.set()
                await finish.wait()

        async def play() -> None:
            await michael.app(scope, receive, send)

        held = -1
        async with anyio.create_task_group() as tasks:
            tasks.start_soon(play)
            with anyio.fail_after(10):
                await sending.wait()
            held = pool.checkedout()
            finish.set()
        return held

    assert michael.portal is not None
    assert michael.portal.call(connections_while_sending) == 0


def test_there_is_a_connection_for_every_thread(settings: Settings) -> None:
    """The app answers on 40 threads, and some wait long for a conversion."""
    settings.database_path.parent.mkdir(parents=True)
    engine = create_db_engine(settings)
    # Were the pool empty, this would wait 30 seconds and then fail.
    engine.pool._timeout = 0  # type: ignore[attr-defined]
    connections = [engine.connect() for _ in range(60)]
    try:
        assert {c.execute(text("SELECT 1")).scalar() for c in connections} == {1}
    finally:
        for connection in connections:
            connection.close()
        engine.dispose()
