"""Answers that the web app and phone apps get alike: audio and pictures."""

from pathlib import Path

from fastapi import Request, status
from fastapi.responses import FileResponse, Response

from songelier.music.pictures import fitted
from songelier.storage.audio_files import AUDIO_TYPES, read_artwork


def audio_response(path: Path) -> FileResponse:
    """An audio file, with its type. Starlette answers Range requests with
    206 Partial Content, so players can seek."""
    return FileResponse(
        path,
        media_type=AUDIO_TYPES.get(path.suffix.lower(), "application/octet-stream"),
    )


def artwork_response(
    request: Request, path: Path, fit: int | None = None
) -> Response | None:
    """The picture embedded in an audio file, fitted within a size if asked;
    None when it has none. Whoever asked keeps it but checks back each time.
    The answer to that comes from the file's size and time, without reading
    it, and a new cover (or any rewrite of the file) shows at once."""
    info = path.stat()
    headers = {
        "Cache-Control": "private, no-cache",
        "ETag": f'"{info.st_mtime_ns:x}-{info.st_size:x}-{fit or ""}"',
    }
    if request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    found = read_artwork(path)
    if found is None:
        return None
    data, media_type = fitted(*found, fit) if fit else found
    return Response(data, media_type=media_type, headers=headers)
