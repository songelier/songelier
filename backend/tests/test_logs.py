"""What the server writes to its logs: never anything that lets a reader log
in. Phone apps send their login in the address, which access logs hold."""

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import suppress

import pytest
from conftest import PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from typer.testing import CliRunner

from songelier import cli
from songelier.people.api_keys import member_for_key
from songelier.settings import Settings

KEY = "not-a-real-key-but-secret"
SALT = "c19b2d"
TOKEN = hashlib.md5((KEY + SALT).encode()).hexdigest()

# The ways to start the server: the Docker image uses the first.
STARTS = {
    "songelier": ["-c", "from songelier.cli import app; app()", "serve"],
    "uvicorn": ["-m", "uvicorn", "--factory", "songelier.app:create_app"],
}

Get = Callable[..., None]


@pytest.fixture(params=STARTS)
def served(
    request: pytest.FixtureRequest, settings_env: Settings
) -> Iterator[tuple[Get, Callable[[], str]]]:
    """A real server: a function to GET from it, and one that stops it and
    gives everything it logged."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = subprocess.Popen(
        [sys.executable, *STARTS[request.param], "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=os.environ | {"PYTHONUNBUFFERED": "1"},
    )

    def get(address: str, body: dict | None = None) -> None:
        """GET, or POST when there is a body."""
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}{address}",
            json.dumps(body).encode() if body else None,
            {"Content-Type": "application/json"},
        )
        with suppress(urllib.error.HTTPError):  # logged all the same
            urllib.request.urlopen(request).read()

    def stop() -> str:
        server.terminate()
        return server.communicate(timeout=20)[0]

    for _ in range(100):
        try:
            get("/api/health")
            break
        except OSError:
            time.sleep(0.1)
    yield get, stop
    server.kill()


def test_the_access_log_holds_no_phone_app_logins(
    served: tuple[Get, Callable[[], str]],
) -> None:
    get, stop = served
    as_key = f"apiKey={KEY}"
    as_password = f"u=anna&p={KEY}"
    as_hex = f"u=anna&p=enc:{KEY.encode().hex()}"
    as_token = f"u=anna&t={TOKEN}&s={SALT}"
    for login in (as_key, as_password, as_hex, as_token):
        get(f"/rest/ping.view?{login}&f=json")
    # Addresses typed a little wrong in the phone app.
    get(f"//rest/getAlbum?{as_key}")
    get(f"/music/rest/getSong?{as_token}")
    get("/api/collection/tracks?search=walk")

    log = stop()

    for secret in (KEY, KEY.encode().hex(), TOKEN, SALT, "apiKey"):
        assert secret not in log
    assert log.count("GET /rest/ping.view ") == 4
    assert "/rest/getAlbum" in log
    assert "/music/rest/getSong" in log
    # The web app's own addresses hold nothing secret.
    assert "/api/collection/tracks?search=walk" in log


def test_the_log_holds_no_invite_link(
    served: tuple[Get, Callable[[], str]], settings_env: Settings
) -> None:
    get, stop = served
    made = CliRunner().invoke(cli.app, ["create-member", "anna"])
    token = made.output.partition("/set-password#")[2].split()[0]

    get("/set-password")  # what a browser asks for: it keeps the rest
    get("/api/password-links/open", {"token": token})
    get("/api/password-links/use", {"token": token, "password": "short"})
    get("/api/password-links/use", {"token": token, "password": PASSWORD})
    get("/api/password-links/use", {"token": token, "password": PASSWORD})

    log = stop()

    assert log.count("POST /api/password-links/use ") == 3
    assert 'POST /api/password-links/use HTTP/1.1" 200' in log
    assert token not in log
    assert hashlib.sha256(token.encode()).hexdigest() not in log
    assert PASSWORD not in log


def test_a_database_error_does_not_show_the_key(client: TestClient) -> None:
    """Errors end up in the log, and SQLAlchemy's name the values."""
    with Session(client.app.state.engine) as db:  # type: ignore[attr-defined]
        db.execute(text("ALTER TABLE api_keys RENAME TO gone"))
        with pytest.raises(OperationalError) as error:
            member_for_key(db, client.app.state.vault, KEY)  # type: ignore[attr-defined]

    assert KEY not in str(error.value)


def test_the_cli_does_not_repeat_the_password(settings_env: Settings) -> None:
    result = CliRunner().invoke(
        cli.app, ["create-member", "anna", "--password", PASSWORD]
    )

    assert result.exit_code == 0
    assert PASSWORD not in result.output
