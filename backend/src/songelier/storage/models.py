"""SQLAlchemy models. Tables are made by the schema migrations.

Timestamps are stored as naive UTC datetimes (SQLite has no time zones); use
``utcnow()`` to make them.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Member(Base):
    """A person who logs in. Usernames are unique ignoring case."""

    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40, collation="NOCASE"), unique=True)
    # None until they choose one with the link an Admin made (people/password_links.py).
    password_hash: Mapped[str | None]
    # Only they and Admins see it.
    email: Mapped[str | None] = mapped_column(String(254))
    # Whether mail sent there has reached them (people/email_addresses.py).
    email_confirmed: Mapped[bool] = mapped_column(default=False)
    admin: Mapped[bool] = mapped_column(default=False)
    # Settings the Member chooses for themselves: see members.MemberColor/Theme.
    color: Mapped[str] = mapped_column(String(20))
    theme: Mapped[str] = mapped_column(String(10), default="system")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # When they last used the app, to the nearest few minutes (see people/sessions.py).
    last_seen_at: Mapped[datetime | None]
    # Their choices in the app, such as song list columns, sort orders and the
    # view last chosen: a JSON object the app reads and writes.
    preferences: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class LoginSession(Base):
    """A logged-in browser. Only a hash of the cookie's token is stored."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    expires_at: Mapped[datetime]
    # For the Member to know it by (people/sessions.py). None from before these were
    # kept, until it is used again.
    device: Mapped[str | None] = mapped_column(String(60))  # people/devices.py
    last_used_at: Mapped[datetime | None]  # to the nearest few minutes

    member: Mapped[Member] = relationship()


class PasswordLink(Base):
    """A Member's invite or reset link, for choosing a password. One each, and
    only a hash of its token is stored."""

    __tablename__ = "password_links"

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), primary_key=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    # The address it was mailed to, if nobody else has seen it. Using it shows
    # that the address is right.
    mailed_to: Mapped[str | None] = mapped_column(String(254))


class MailedCode(Base):
    """A code mailed to a Member, to log in or to confirm an address
    (people/mailed_codes.py). It works with the token of the browser it is for."""

    __tablename__ = "mailed_codes"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64))  # with the token
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(10))  # mailed_codes.CodeKind
    # Where it was mailed, and for confirming, the address that will be theirs.
    email: Mapped[str] = mapped_column(String(254))
    tries: Mapped[int] = mapped_column(default=0)
    expires_at: Mapped[datetime]


class ApiKey(Base):
    """A key a phone app logs in with over OpenSubsonic, as the password. It
    is encrypted and not hashed, because most apps send a token made from the
    password, and checking one needs the key itself (ADR-0007)."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(60))
    encrypted_key: Mapped[str | None] = mapped_column(String(255))  # people/vault.py
    # Only for keys from before they were encrypted, until the app starts with
    # a secret key.
    readable_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # When a phone app last used it, to the nearest few minutes.
    last_used_at: Mapped[datetime | None]

    member: Mapped[Member] = relationship()


class FailedLogin(Base):
    """A failed login, kept for a day for rate-limiting (people/limits.py)."""

    __tablename__ = "failed_logins"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), index=True)  # lowercased
    client: Mapped[str] = mapped_column(String(64), index=True)
    # The KnownBrowser it came from, by its token's hash, if any.
    browser: Mapped[str | None] = mapped_column(String(64))
    at: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class KnownBrowser(Base):
    """A browser where a Member has logged in, which others can't lock them out
    of (people/limits.py). Several Members may share one. Only a hash of its cookie's
    token is stored."""

    __tablename__ = "known_browsers"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    used_at: Mapped[datetime]  # when the Member last logged in there


class MailRequest(Base):
    """Someone asking for a mail with a link or a code, kept for a day for
    rate-limiting."""

    __tablename__ = "mail_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))  # auth.MailKind
    # Lowercased, and not always a Member's.
    username: Mapped[str] = mapped_column(String(40), index=True)
    client: Mapped[str] = mapped_column(String(64), index=True)
    at: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class Track(Base):
    """One audio file held by the app, with its shared metadata.

    Text fields are empty strings when the tag is missing. While ``in_inbox``
    the Track is only in its importer's Inbox and ``path`` is relative to the
    Inbox folder; afterwards it is in the Collection, ``path`` is relative to
    the music root and ``imported_at`` is when it was added to the Collection,
    or for one that came with a Migration, when its owner got it.
    """

    __tablename__ = "tracks"
    # Ids are never reused (AUTOINCREMENT): artwork is cached by id, queues
    # hold ids, and the transcode cache is keyed by id.
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(default="")
    artist: Mapped[str] = mapped_column(default="")
    album: Mapped[str] = mapped_column(default="")
    album_artist: Mapped[str] = mapped_column(default="")
    genre: Mapped[str] = mapped_column(default="")
    year: Mapped[int | None]
    track_number: Mapped[int | None]
    track_count: Mapped[int | None]
    disc_number: Mapped[int | None]
    disc_count: Mapped[int | None]
    compilation: Mapped[bool] = mapped_column(default=False)
    has_artwork: Mapped[bool] = mapped_column(default=False)
    seconds: Mapped[float]
    codec: Mapped[str] = mapped_column(String(20))
    # Album title and album artist, lower-cased and trimmed: groups Albums.
    album_key: Mapped[str] = mapped_column(index=True)

    path: Mapped[str]
    # The file name it was uploaded with, shown in the Inbox.
    source_name: Mapped[str] = mapped_column(default="")
    in_inbox: Mapped[bool] = mapped_column(default=True, index=True)
    imported_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("members.id", ondelete="SET NULL"), index=True
    )
    imported_at: Mapped[datetime] = mapped_column(default=utcnow)
    # The Migration that held it back. From the Inbox it goes into the Library
    # of that Migration's Member, if there is one, and not the importer's.
    migration_id: Mapped[int | None] = mapped_column(
        ForeignKey("migrations.id"), index=True
    )
    # Where it was in the folder of the Migration it came with. It tells the song
    # when the same folder is moved in again, whatever its tags are by then.
    source_path: Mapped[str | None]
    # Whether it came from the Watched folder, whose program may replace its
    # file with a better one (ADR-0012).
    watched: Mapped[bool] = mapped_column(default=False)

    imported_by: Mapped[Member | None] = relationship()


class LibraryEntry(Base):
    """A Track in one Member's Library, with that Member's own data for it."""

    __tablename__ = "library_entries"

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), primary_key=True
    )
    track_id: Mapped[int] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    rating: Mapped[int] = mapped_column(default=0)  # 0-5 stars
    mark: Mapped[str | None] = mapped_column(String(10))  # "loved" or "disliked"
    plays: Mapped[int] = mapped_column(default=0)
    last_played: Mapped[datetime | None]
    added_at: Mapped[datetime] = mapped_column(default=utcnow)

    track: Mapped[Track] = relationship()


class MigrationMatch(Base):
    """A song of a Migration that Songelier has already, until that is finished.
    It isn't sent, but joins the Member's Library at the end
    (migration/songs_there.py)."""

    __tablename__ = "migration_matches"

    id: Mapped[int] = mapped_column(primary_key=True)
    migration_id: Mapped[int] = mapped_column(
        ForeignKey("migrations.id", ondelete="CASCADE"), index=True
    )
    track_id: Mapped[int] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), index=True
    )
    # The file in the folder, for telling whether it is the better one.
    path: Mapped[str]
    size: Mapped[int] = mapped_column(BigInteger)
    seconds: Mapped[float]
    codec: Mapped[str] = mapped_column(String(20))
    # What the library file knows, as music.listening_history.SongHistory.
    history: Mapped[dict[str, Any]] = mapped_column(JSON)
    # For a round of the Watched folder: whether the file replaces the Track's
    # (ADR-0012), where it goes in the music folder, saved before it moves, and
    # whether that is done. Or why it doesn't replace it.
    replace: Mapped[bool] = mapped_column(default=False)
    target: Mapped[str | None]
    replaced: Mapped[bool] = mapped_column(default=False)
    not_replaced: Mapped[str | None]


class MigratedPlays(Base):
    """How many plays of a song in someone's iTunes or Music library a Library
    entry has had already, so that another Migration of that library adds only
    the newer ones. Forgotten with the entry."""

    __tablename__ = "migrated_plays"
    __table_args__ = (
        ForeignKeyConstraint(
            ["member_id", "track_id"],
            ["library_entries.member_id", "library_entries.track_id"],
            ondelete="CASCADE",
        ),
    )

    member_id: Mapped[int] = mapped_column(primary_key=True)
    track_id: Mapped[int] = mapped_column(primary_key=True)
    song: Mapped[str] = mapped_column(primary_key=True)  # its id in the library
    plays: Mapped[int]


class WaitingHistory(Base):
    """The listening history of a Track that a Migration held back, until it is
    added from the Inbox to the Collection."""

    __tablename__ = "waiting_history"

    track_id: Mapped[int] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True
    )
    # As music.listening_history.SongHistory.
    history: Mapped[dict[str, Any]] = mapped_column(JSON)


class Playlist(Base):
    """A Member's own ordered list of songs from their Library."""

    __tablename__ = "playlists"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # When its name or songs last changed, for phone apps that keep a copy.
    changed_at: Mapped[datetime] = mapped_column(default=utcnow)
    # Its id in the iTunes or Music library it came from with a Migration.
    library_id: Mapped[str | None]


class PlaylistEntry(Base):
    """One place in a Playlist. The same Track may fill several places.

    An entry points at its Member's Library entry, not just the Track: the
    database itself then keeps Playlists inside the Library, and removing a
    song from the Library (or the Track from the Collection) removes it from
    that Member's Playlists.
    """

    __tablename__ = "playlist_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["member_id", "track_id"],
            ["library_entries.member_id", "library_entries.track_id"],
            ondelete="CASCADE",
        ),
        Index("ix_playlist_entries_library_entry", "member_id", "track_id"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    playlist_id: Mapped[int] = mapped_column(
        ForeignKey("playlists.id", ondelete="CASCADE"), index=True
    )
    member_id: Mapped[int]  # the Playlist's Member
    track_id: Mapped[int]
    position: Mapped[int]  # 0, 1, 2 ... in the Playlist
    # Its place in the library it came from with a Migration, for putting songs
    # that come later in theirs.
    place: Mapped[int | None]


class PlaylistGap(Base):
    """A song that a Playlist from a Migration is still without, as it waits in
    an Inbox or didn't come along (migration/playlists.py)."""

    __tablename__ = "playlist_gaps"

    playlist_id: Mapped[int] = mapped_column(
        ForeignKey("playlists.id", ondelete="CASCADE"), primary_key=True
    )
    place: Mapped[int] = mapped_column(primary_key=True)  # as PlaylistEntry.place
    song: Mapped[str] = mapped_column(index=True)  # its id in the library


class Job(Base):
    """Work the app does in the background, such as an Import (see jobs.py).

    A job is queued, then running, then done or failed. One left running when
    the app stopped is queued again when it starts.
    """

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    # Whose job it is, for showing it to them. None for the app's own work.
    member_id: Mapped[int | None] = mapped_column(
        ForeignKey("members.id", ondelete="CASCADE"), index=True
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(10), default="queued", index=True)
    done: Mapped[int] = mapped_column(default=0)
    total: Mapped[int] = mapped_column(default=0)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    finished_at: Mapped[datetime | None]


class Migration(Base):
    """An Admin moving a music collection in from a folder on their computer
    (songelier.migration). Not a schema migration. There is one at a time; the finished
    ones are kept for their reports."""

    __tablename__ = "migrations"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    # The Admin who runs it, on the computer with the music.
    started_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("members.id", ondelete="SET NULL")
    )
    # Whose Library the music goes into. None: only into the Collection.
    member_id: Mapped[int | None] = mapped_column(
        ForeignKey("members.id", ondelete="SET NULL")
    )
    folder: Mapped[str]  # its name, for recognising it
    # A round of the Watched folder (ADR-0012), which the server runs itself.
    watched: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # "scan" until the music is being sent, then "upload", "stopping", and in
    # the end "done" or "stopped".
    status: Mapped[str] = mapped_column(String(10), default="scan")
    finished_at: Mapped[datetime | None]
    # When the folder was last looked through to the end.
    scanned_at: Mapped[datetime | None]
    # Files in the folder that aren't music, which are left alone.
    other_files: Mapped[int] = mapped_column(default=0)
    # What the Admin unticked: folders, and Albums by their key.
    skip_folders: Mapped[list[str]] = mapped_column(JSON, default=list)
    skip_albums: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Artists' names that aren't corrected, as the Admin switched that off.
    keep_names: Mapped[list[str]] = mapped_column(JSON, default=list)
    # The iTunes or Music library file in the folder: where it is, with its
    # size and time, and what it says (migration/itunes_library.py). Only loaded
    # when asked.
    library_file: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    library: Mapped[dict[str, Any] | None] = mapped_column(JSON, deferred=True)
    # The plan as it was when the sending began (migration.review.PlanOut), and
    # what came of it (migration.report.Outcome): together the Migration report.
    plan: Mapped[dict[str, Any] | None] = mapped_column(JSON, deferred=True)
    outcome: Mapped[dict[str, Any] | None] = mapped_column(JSON, deferred=True)

    started_by: Mapped[Member | None] = relationship(foreign_keys=[started_by_id])


class MigrationFile(Base):
    """A file in the folder of a Migration, as the scan found it."""

    __tablename__ = "migration_files"

    migration_id: Mapped[int] = mapped_column(
        ForeignKey("migrations.id", ondelete="CASCADE"), primary_key=True
    )
    path: Mapped[str] = mapped_column(primary_key=True)  # in the folder
    size: Mapped[int] = mapped_column(BigInteger)
    # Milliseconds since 1970, as the browser gives it. With the size it tells
    # whether the file must be read again.
    modified: Mapped[int] = mapped_column(BigInteger)
    # The tags as storage.TrackMetadata. None when it can't be read, or isn't
    # something to read tags from.
    tags: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    has_video: Mapped[bool] = mapped_column(default=False)


class WatchedFile(Base):
    """A file in the Watched folder that a round has seen (migration/watched.py).
    One that is new, or has changed since, is brought in by the next round."""

    __tablename__ = "watched_files"

    path: Mapped[str] = mapped_column(primary_key=True)  # in the folder
    size: Mapped[int] = mapped_column(BigInteger)
    modified: Mapped[int] = mapped_column(BigInteger)  # nanoseconds since 1970


class MigrationAlbum(Base):
    """An Album a Migration is moving in, until that is finished."""

    __tablename__ = "migration_albums"

    id: Mapped[int] = mapped_column(primary_key=True)  # in the order of sending
    migration_id: Mapped[int] = mapped_column(
        ForeignKey("migrations.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str]
    artist: Mapped[str]
    # Whether it goes into the Admin's Inbox instead of the Collection.
    held: Mapped[bool] = mapped_column(default=False)
    # Whether the Collection has songs of it already, and gets the rest.
    completes: Mapped[bool] = mapped_column(default=False)
    # When it joined the Collection or the Inbox, with all its songs at once.
    arrived_at: Mapped[datetime | None]
    # Why it couldn't, if it has been tried. It is tried again.
    error: Mapped[str | None]


class MigrationSong(Base):
    """A song of such an Album. It is waited for until it has a file here (its
    ``inbox_path``), or a ``problem``."""

    __tablename__ = "migration_songs"

    id: Mapped[int] = mapped_column(primary_key=True)
    album_id: Mapped[int] = mapped_column(
        ForeignKey("migration_albums.id", ondelete="CASCADE"), index=True
    )
    path: Mapped[str]  # in the folder
    size: Mapped[int] = mapped_column(BigInteger)
    # A picture next to it in the folder, when it has no cover of its own.
    cover: Mapped[str | None]
    # The tags it is to have, then those it has here, as storage.TrackMetadata.
    tags: Mapped[dict[str, Any]] = mapped_column(JSON)
    # What the library file knows, as music.listening_history.SongHistory.
    history: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # Where it waits for the rest of the Album, in the Inbox folder.
    inbox_path: Mapped[str | None]
    # Why it doesn't come along after all.
    problem: Mapped[str | None]
    # Where it goes in the music folder, or for a held-back Album in the Inbox
    # folder, saved before the file moves.
    target: Mapped[str | None]
    track_id: Mapped[int | None] = mapped_column(
        ForeignKey("tracks.id", ondelete="SET NULL"), index=True
    )
