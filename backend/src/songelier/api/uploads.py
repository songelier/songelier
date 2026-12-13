"""Uploads: refused before they are read, unless a Member is logged in and the
disk has room.

FastAPI reads a form, files and all, before it runs a route's dependencies, so
the login check there comes too late for an upload: anyone could fill the
server's disk. Routes taking files use `UploadRoute`, which checks first. How
much a request may send is FastAPI's `max_body_size`, set in app.py and on the
routes.
"""

import tempfile
from collections import Counter
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session
from starlette.types import Message

from songelier.api.auth import visitor_of
from songelier.errors import NO_ROOM
from songelier.people.sessions import valid_session
from songelier.storage.audio_files import MAX_IMAGE_BYTES
from songelier.storage.files import has_room

# For the routes that take one cover: the picture, and the form around it.
MAX_COVER_UPLOAD = MAX_IMAGE_BYTES + 1024 * 1024
# How often the disk is checked while an upload comes in.
CHECK_EVERY = 64 * 1024 * 1024


def cover_bytes(image: UploadFile) -> bytes:
    """What was sent as a cover. No more of it is read than shows that it is too
    big, which is for the domain to say."""
    return image.file.read(MAX_IMAGE_BYTES + 1)


def _require_room(folder: Path, needed: int = 0) -> None:
    # Not the domain's NoRoom: while a form is read, FastAPI takes any error
    # but its own for a garbled form.
    if not has_room(folder, needed):
        raise HTTPException(status.HTTP_507_INSUFFICIENT_STORAGE, NO_ROOM)


def _check(request: Request) -> None:
    """The login, then room for what the request says it sends."""
    with Session(request.app.state.engine) as db:
        valid_session(db, visitor_of(request))
    length = request.headers.get("content-length", "")
    size = int(length) if length.isdecimal() else 0
    # It is stored twice for a moment: as it comes in, then with the Inbox.
    folders = (Path(tempfile.gettempdir()), request.app.state.storage.inbox_dir)
    needed: Counter[int] = Counter()
    for folder in folders:
        disk = folder.stat().st_dev
        needed[disk] += size
        _require_room(folder, needed[disk])


class UploadRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handle = super().get_route_handler()

        async def checked(request: Request) -> Response:
            await run_in_threadpool(_check, request)
            unchecked = 0

            async def receive() -> Message:
                nonlocal unchecked
                message = await request.receive()
                unchecked += len(message.get("body", b""))
                if unchecked >= CHECK_EVERY:
                    unchecked = 0
                    _require_room(Path(tempfile.gettempdir()))
                return message

            return await handle(Request(request.scope, receive))

        return checked
