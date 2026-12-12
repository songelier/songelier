"""Configuration, read from environment variables."""

import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

ENV_PREFIX = "SONGELIER_"


@dataclass(frozen=True)
class Settings:
    """Where the app keeps its files.

    The defaults suit the dev loop, run from the backend folder. In Docker every
    value is set explicitly.
    """

    music_root: Path = Path("../dev-music")
    # Imported files wait here, outside the music folder, until they are added
    # to the Collection (ADR-0005).
    inbox_dir: Path = Path(".data/inbox")
    database_path: Path = Path(".data/songelier.db")
    transcode_cache: Path = Path(".data/transcode-cache")
    # The most the transcode cache may hold, 10 GB unless set. The copies
    # used least recently are removed at startup and each night until it
    # fits. No cap when None.
    transcode_cache_max_bytes: int | None = 10_000_000_000
    backup_dir: Path = Path(".data/backups")
    # How many nightly backups to keep, newest first (ADR-0004).
    backup_keep: int = 14
    # Back up the database and tidy the transcode cache every night while
    # the app runs. Off in tests.
    nightly_backup: bool = True
    static_dir: Path | None = None
    # How long a login lasts without being used. Using it extends it again.
    session_lifetime: timedelta = timedelta(days=90)
    # Login cookies are only sent over HTTPS. Browsers treat http://localhost
    # as secure, so this only needs turning off for plain HTTP on other hosts.
    secure_cookies: bool = True
    # The most one Import may send, 10 GB unless set, and the most its zips
    # may unpack to. Every other request is limited to far less (app.py).
    max_import_bytes: int = 10_000_000_000
    # The address people open the app at, such as https://music.example.com.
    # Only the command line needs it, to print whole links.
    public_address: str | None = None
    # Serve the API's documentation at /docs, for development.
    api_docs: bool = False
    # Run background jobs at once, inside the request that queues them. For
    # tests, so they see a job's result without waiting.
    run_jobs_inline: bool = False
    # Sent with cover searches, as MusicBrainz asks (ADR-0006): an email
    # address or URL of whoever runs the app. Kept out of the repo.
    lookup_contact: str | None = None

    @classmethod
    def from_env(cls) -> Settings:
        def path(name: str, default: Path) -> Path:
            return Path(os.environ.get(ENV_PREFIX + name, default))

        static = os.environ.get(ENV_PREFIX + "STATIC_DIR")
        # In GB; 0 means no cap.
        cache_gb = float(os.environ.get(ENV_PREFIX + "TRANSCODE_CACHE_MAX_GB", 10))
        return cls(
            music_root=path("MUSIC_ROOT", cls.music_root),
            inbox_dir=path("INBOX_DIR", cls.inbox_dir),
            database_path=path("DATABASE_PATH", cls.database_path),
            transcode_cache=path("TRANSCODE_CACHE", cls.transcode_cache),
            transcode_cache_max_bytes=(
                int(cache_gb * 1_000_000_000) if cache_gb > 0 else None
            ),
            max_import_bytes=int(
                float(os.environ.get(ENV_PREFIX + "MAX_IMPORT_GB", 10)) * 1_000_000_000
            ),
            backup_dir=path("BACKUP_DIR", cls.backup_dir),
            backup_keep=max(1, int(os.environ.get(ENV_PREFIX + "BACKUP_KEEP", 14))),
            static_dir=Path(static) if static else None,
            session_lifetime=timedelta(
                days=int(os.environ.get(ENV_PREFIX + "SESSION_DAYS", 90))
            ),
            secure_cookies=os.environ.get(ENV_PREFIX + "SECURE_COOKIES", "true")
            != "false",
            public_address=os.environ.get(ENV_PREFIX + "PUBLIC_ADDRESS") or None,
            api_docs=os.environ.get(ENV_PREFIX + "API_DOCS") == "true",
            lookup_contact=os.environ.get(ENV_PREFIX + "LOOKUP_CONTACT") or None,
        )

    def ensure_dirs(self) -> None:
        """Create the folders the app writes to, if they are missing."""
        for directory in (
            self.music_root,
            self.inbox_dir,
            self.database_path.parent,
            self.transcode_cache,
            self.backup_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
