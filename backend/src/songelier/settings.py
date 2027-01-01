"""Configuration, read from environment variables."""

import os
from dataclasses import dataclass, field
from datetime import timedelta
from email.utils import parseaddr
from pathlib import Path

ENV_PREFIX = "SONGELIER_"


class SettingsError(ValueError):
    """Settings that can't work; the message says which."""


# How the connection to the mail server is encrypted, and the usual ports.
MAIL_PORTS = {"starttls": 587, "tls": 465, "none": 25}


@dataclass(frozen=True)
class MailSettings:
    """The SMTP server that mails are sent through (ADR-0009)."""

    host: str
    sender: str  # "music@example.com" or "Songelier <music@example.com>"
    port: int = 587
    security: str = "starttls"  # one of MAIL_PORTS
    username: str = ""
    password: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if self.security not in MAIL_PORTS:
            raise SettingsError(
                f"{ENV_PREFIX}SMTP_SECURITY must be starttls, tls or none."
            )
        if self.username and self.security == "none":
            raise SettingsError(
                f"{ENV_PREFIX}SMTP_USERNAME needs an encrypted connection: the"
                " password would be sent readable."
            )
        if "@" not in self.sender_address:
            raise SettingsError(f"{ENV_PREFIX}MAIL_FROM must be an email address.")

    @property
    def sender_address(self) -> str:
        return parseaddr(self.sender)[1]

    @property
    def sender_domain(self) -> str:
        return self.sender_address.rpartition("@")[2]


def _mail_from_env(public_address: str | None) -> MailSettings | None:
    """The mail server, or None when there is none."""

    def get(name: str) -> str:
        return os.environ.get(ENV_PREFIX + name, "").strip()

    if not get("SMTP_HOST"):
        return None
    if not get("MAIL_FROM") or not public_address:
        raise SettingsError(
            f"Sending mail needs {ENV_PREFIX}MAIL_FROM, and"
            f" {ENV_PREFIX}PUBLIC_ADDRESS for the links in it."
        )
    if not public_address.startswith(("https://", "http://")):
        raise SettingsError(
            f"{ENV_PREFIX}PUBLIC_ADDRESS must start with https:// or http://."
        )
    security = get("SMTP_SECURITY") or "starttls"
    return MailSettings(
        host=get("SMTP_HOST"),
        sender=get("MAIL_FROM"),
        port=int(get("SMTP_PORT") or MAIL_PORTS.get(security, 0)),
        security=security,
        username=get("SMTP_USERNAME"),
        password=os.environ.get(ENV_PREFIX + "SMTP_PASSWORD", ""),
    )


# Enough for a random secret that can't be guessed.
MIN_SECRET_KEY_LENGTH = 32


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
    # For links in mails, and whole links on the command line. No "/" at the end.
    public_address: str | None = None
    # Where mails are sent through. With it, logging in takes a mailed code, and
    # Members need an email address. Without it, Admins pass links on themselves.
    mail: MailSettings | None = None
    # What the API keys in the database are encrypted with (people/vault.py). Without
    # it, phone apps are off.
    secret_key: str | None = field(default=None, repr=False)
    # The most API keys one Member may have. Keys over it keep working; the
    # Member makes no more until they are under it.
    max_api_keys: int = 20
    # Serve the API's documentation at /docs, for development.
    api_docs: bool = False
    # Run background jobs at once, inside the request that queues them. For
    # tests, so they see a job's result without waiting.
    run_jobs_inline: bool = False
    # Finding covers online, the only outside service (ADR-0006). Off, the app
    # makes no requests to anything outside at all, apart from mail.
    cover_search: bool = True
    # Sent with cover searches, as MusicBrainz asks (ADR-0006): an email
    # address or URL of whoever runs the app. Kept out of the repo.
    lookup_contact: str | None = None
    # Jamendo's client id for this instance: with it, Discover finds music
    # there (ADR-0013). Jamendo asks every application to register its own.
    jamendo_client_id: str | None = field(default=None, repr=False)
    # A folder that another program fills with music, such as Lidarr, mounted
    # read-only. What is new there comes in by itself (ADR-0012). None: off.
    watched_folder: Path | None = None
    # How often the Watched folder is looked through, besides when the other
    # program asks.
    watch_every: timedelta = timedelta(minutes=15)

    def __post_init__(self) -> None:
        if self.secret_key and len(self.secret_key) < MIN_SECRET_KEY_LENGTH:
            raise SettingsError(
                f"{ENV_PREFIX}SECRET_KEY needs at least {MIN_SECRET_KEY_LENGTH}"
                " characters. Make one with: openssl rand -base64 32"
            )
        if self.max_api_keys < 1:
            raise SettingsError(f"{ENV_PREFIX}MAX_API_KEYS needs to be at least 1.")

    @classmethod
    def from_env(cls) -> Settings:
        def path(name: str, default: Path) -> Path:
            return Path(os.environ.get(ENV_PREFIX + name, default))

        static = os.environ.get(ENV_PREFIX + "STATIC_DIR")
        watched = os.environ.get(ENV_PREFIX + "WATCHED_FOLDER", "").strip()
        public_address = (
            os.environ.get(ENV_PREFIX + "PUBLIC_ADDRESS", "").strip().rstrip("/")
            or None
        )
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
            public_address=public_address,
            mail=_mail_from_env(public_address),
            secret_key=os.environ.get(ENV_PREFIX + "SECRET_KEY", "").strip() or None,
            max_api_keys=int(os.environ.get(ENV_PREFIX + "MAX_API_KEYS", 20)),
            api_docs=os.environ.get(ENV_PREFIX + "API_DOCS") == "true",
            cover_search=os.environ.get(ENV_PREFIX + "COVER_SEARCH", "true") != "false",
            lookup_contact=os.environ.get(ENV_PREFIX + "LOOKUP_CONTACT") or None,
            jamendo_client_id=os.environ.get(
                ENV_PREFIX + "JAMENDO_CLIENT_ID", ""
            ).strip()
            or None,
            watched_folder=Path(watched) if watched else None,
            watch_every=timedelta(
                minutes=max(1, int(os.environ.get(ENV_PREFIX + "WATCH_MINUTES", 15)))
            ),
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
