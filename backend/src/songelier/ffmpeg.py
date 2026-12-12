"""Converting songs with ffmpeg, kept on a short leash.

ffmpeg reads files that Members uploaded, so it gets only what a conversion
needs: it is told what the file is, rather than guessing (a "song" could be a
playlist pointing at other files), it may only open local files, and it is
stopped when it takes too long. Only a few conversions run at once, and the
same one never twice.
"""

import subprocess
import threading
import uuid
from concurrent.futures import Future
from pathlib import Path

# Far more than a long concert takes, also on a slow server.
TIME_LIMIT = 10 * 60  # seconds
AT_ONCE = 2
# Each waits on one of the app's 40 threads, which it needs for the rest.
MAX_WAITING = 12

# ffmpeg's name for the container each codec comes in (`Track.codec`).
CONTAINERS = {
    "mp3": "mp3",
    "aac": "mov",
    "alac": "mov",
    "flac": "flac",
    "vorbis": "ogg",
    "opus": "ogg",
}


class TranscodeError(Exception):
    """ffmpeg could not convert a file."""


class TranscodeBusy(TranscodeError):
    """Too many conversions are waiting already."""


def convert(source: Path, codec: str, target: Path, options: list[str]) -> None:
    """Convert a song's audio. The finished file appears whole, or not at all.

    Raises TranscodeError when ffmpeg can't, or takes too long."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{uuid.uuid4().hex}{target.suffix}")
    command = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"]
    command += ["-protocol_whitelist", "file", "-f", CONTAINERS[codec]]
    command += ["-i", f"file:{source}", "-map", "0:a:0", *options, f"file:{temporary}"]
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=TIME_LIMIT)
        temporary.replace(target)
    except subprocess.CalledProcessError as error:
        raise TranscodeError(error.stderr.decode(errors="replace")) from error
    except subprocess.TimeoutExpired as error:
        raise TranscodeError(f"stopped after {TIME_LIMIT} seconds") from error
    finally:
        temporary.unlink(missing_ok=True)


class Conversions:
    """The conversions of one installation, a few at a time."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._slots = threading.Semaphore(AT_ONCE)
        self._running: dict[Path, Future[None]] = {}
        self._callers = 0

    def make(self, source: Path, codec: str, target: Path, options: list[str]) -> None:
        """Convert a song, after those before it. Whoever asks for the same
        target meanwhile waits for that one.

        Raises TranscodeBusy when too many are waiting, and TranscodeError
        when ffmpeg can't convert the file."""
        with self._lock:
            if self._callers >= AT_ONCE + MAX_WAITING:
                raise TranscodeBusy("too many conversions are waiting")
            conversion = self._running.get(target)
            first = conversion is None
            if conversion is None:
                # One may have finished since the caller looked.
                if target.exists():
                    return
                conversion = self._running[target] = Future()
            self._callers += 1
        try:
            if not first:
                conversion.result()
                return
            try:
                with self._slots:
                    convert(source, codec, target, options)
                conversion.set_result(None)
            except BaseException as error:
                conversion.set_exception(error)
                raise
            finally:
                with self._lock:
                    del self._running[target]
        finally:
            with self._lock:
                self._callers -= 1
