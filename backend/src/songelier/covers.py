"""Finding a cover online for an Album (ticket 26, ADR-0006).

Only when a Member asks: the server searches MusicBrainz for the Album's
editions and fetches their covers from the Cover Art Archive, at most 1200
pixels. The browser sees them through this server, and a chosen cover is
uploaded back like any picture, so it gets the same checks and job.
"""

import hashlib
import json
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from importlib.metadata import version
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, StringConstraints

from songelier.auth import current_member
from songelier.storage import MAX_IMAGE_BYTES, image_type

MUSICBRAINZ = "https://musicbrainz.org/ws/2/release/"
COVER_ART_ARCHIVE = "https://coverartarchive.org"
MAX_PIXELS = 1200
# MusicBrainz is often busy for a moment: tries, a longer pause each time.
MUSICBRAINZ_TRIES = 4
MAX_CANDIDATES = 6
# Editions whose covers are tried, best matches first.
EDITIONS_TRIED = 12
# Covers kept for previews and picking: a few searches' worth.
REMEMBERED = 60


class NotFound(Exception):
    """The service has nothing at that address."""


class Unavailable(Exception):
    """The service can't be reached, or is busy."""


Fetch = Callable[[str], bytes]


def user_agent(contact: str | None) -> str:
    """How requests name the app, as MusicBrainz asks: name, version, contact."""
    name = f"Songelier/{version('songelier')}"
    return f"{name} ( {contact} )" if contact else name


def web_fetch(agent: str) -> Fetch:
    """Fetch from the internet, following redirects, at most an image's size."""

    def fetch(url: str) -> bytes:
        request = urllib.request.Request(url, headers={"User-Agent": agent})
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.read(MAX_IMAGE_BYTES + 1)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise NotFound(url) from error
            raise Unavailable(url) from error
        except OSError as error:  # no network, refused, timed out
            raise Unavailable(url) from error

    return fetch


def image_size(data: bytes) -> tuple[int, int] | None:
    """Width and height of a JPEG or PNG image, read from its header."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return int.from_bytes(data[16:20]), int.from_bytes(data[20:24])
    i = 2
    while data.startswith(b"\xff\xd8") and i + 9 < len(data):
        if data[i] != 0xFF:
            return None
        marker = data[i + 1]
        # A start-of-frame segment holds the size.
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7 : i + 9]), int.from_bytes(
                data[i + 5 : i + 7]
            )
        i += 2 + int.from_bytes(data[i + 2 : i + 4])
    return None


def shrink(data: bytes, mime: str) -> bytes:
    """A JPEG of the JPEG or PNG image, scaled to fit within MAX_PIXELS. As
    for songs (ffmpeg.py), ffmpeg is told what it reads and opens nothing
    else."""
    reader = "png_pipe" if mime == "image/png" else "jpeg_pipe"
    fit = f"scale={MAX_PIXELS}:{MAX_PIXELS}:force_original_aspect_ratio=decrease"
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-protocol_whitelist", "pipe", "-f", reader]
        + ["-i", "pipe:0", "-vf", fit, "-frames:v", "1"]
        + ["-pix_fmt", "yuvj420p", "-q:v", "2", "-c:v", "mjpeg"]
        + ["-f", "image2pipe", "pipe:1"],
        input=data,
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout


def phrase(text: str) -> str:
    """Text as a quoted phrase in a MusicBrainz search."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


@dataclass(frozen=True)
class Cover:
    id: str
    data: bytes
    mime: str
    width: int
    height: int


class CoverFinder:
    """Searches for covers, and keeps the ones found for a while.

    MusicBrainz is asked at most once every `pause` seconds, as it asks."""

    def __init__(self, fetch: Fetch, pause: float = 1.0) -> None:
        self._fetch = fetch
        self._pause = pause
        self._lock = threading.Lock()
        self._last = 0.0
        self._found: OrderedDict[str, Cover] = OrderedDict()

    def search(self, artist: str | None, album: str) -> list[Cover]:
        """Covers of the Album's best matching editions, largest first.

        Raises Unavailable when MusicBrainz can't be reached."""
        query = f"release:{phrase(album)}"
        if artist:
            query += f" AND artist:{phrase(artist)}"
        params = urllib.parse.urlencode({"query": query, "fmt": "json", "limit": 25})
        releases = self._musicbrainz(f"{MUSICBRAINZ}?{params}").get("releases", [])
        # Each album's own pick first, then its editions' covers.
        groups = dict.fromkeys(r["release-group"]["id"] for r in releases)
        paths = [f"release-group/{g}" for g in list(groups)[:3]]
        paths += [f"release/{r['id']}" for r in releases]
        with ThreadPoolExecutor(6) as pool:
            images = pool.map(self._cover, paths[:EDITIONS_TRIED])
            covers: list[Cover] = []
            seen: set[str] = set()
            for cover in images:
                if cover is None or len(covers) == MAX_CANDIDATES:
                    continue
                digest = hashlib.sha256(cover.data).hexdigest()
                if digest not in seen:
                    seen.add(digest)
                    covers.append(cover)
        covers.sort(key=lambda c: c.width * c.height, reverse=True)
        with self._lock:
            for cover in covers:
                self._found[cover.id] = cover
            while len(self._found) > REMEMBERED:
                self._found.popitem(last=False)
        return covers

    def cover(self, cover_id: str) -> Cover | None:
        with self._lock:
            return self._found.get(cover_id)

    def _musicbrainz(self, url: str) -> dict:
        """Ask MusicBrainz, again after longer pauses while it's busy: often
        it is, for a moment."""
        for attempt in range(1, MUSICBRAINZ_TRIES + 1):
            with self._lock:
                wait = self._last + self._pause * attempt - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                try:
                    return json.loads(self._fetch(url))
                except Unavailable:
                    if attempt == MUSICBRAINZ_TRIES:
                        raise
                except NotFound, ValueError:
                    return {}
                finally:
                    self._last = time.monotonic()
        return {}

    def _cover(self, path: str) -> Cover | None:
        """An edition's front cover, checked and at most MAX_PIXELS, if any."""
        try:
            data = self._fetch(f"{COVER_ART_ARCHIVE}/{path}/front-1200")
        except NotFound, Unavailable:
            return None
        mime = image_type(data)
        size = image_size(data) if mime and len(data) <= MAX_IMAGE_BYTES else None
        if mime is None or size is None:
            return None
        if max(size) > MAX_PIXELS:
            try:
                data = shrink(data, mime)
            except subprocess.SubprocessError:
                return None
            mime, size = "image/jpeg", image_size(data)
            if size is None:
                return None
        return Cover(uuid.uuid4().hex, data, mime, *size)


router = APIRouter(prefix="/api/covers", dependencies=[Depends(current_member)])


def get_finder(request: Request) -> CoverFinder:
    return request.app.state.covers


Finder = Annotated[CoverFinder, Depends(get_finder)]
Term = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class SearchIn(BaseModel):
    artist: Term | None = None
    album: Annotated[Term, StringConstraints(min_length=1)]


class CoverOut(BaseModel):
    id: str
    width: int
    height: int


class SearchOut(BaseModel):
    covers: list[CoverOut]


@router.post("/search")
def search(body: SearchIn, finder: Finder) -> SearchOut:
    """Look an Album up by album artist (or artist) and album, or the album
    alone for a Compilation, and offer the covers found."""
    try:
        covers = finder.search(body.artist or None, body.album)
    except Unavailable as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Can't reach MusicBrainz right now. Try again later, or choose a picture.",
        ) from error
    return SearchOut(
        covers=[CoverOut(id=c.id, width=c.width, height=c.height) for c in covers]
    )


@router.get("/{cover_id}")
def preview(cover_id: str, finder: Finder) -> Response:
    """A cover found by a search, at the size it would be saved."""
    cover = finder.cover(cover_id)
    if cover is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That cover is gone.")
    return Response(cover.data, media_type=cover.mime)
