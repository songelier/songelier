"""The ``songelier`` command line, for Admin tasks run on the server."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

import typer
import uvicorn
from sqlalchemy.orm import Session

from songelier.people.email_addresses import check_email
from songelier.people.members import (
    MemberColor,
    MemberError,
    create_member,
    find_member,
)
from songelier.people.password_links import NewLink, make_link
from songelier.people.passwords import PasswordError
from songelier.settings import Settings
from songelier.storage.backup import take_backup
from songelier.storage.db import create_db_engine, upgrade_schema
from songelier.storage.transcode_cache import TranscodeCache

app = typer.Typer(no_args_is_help=True)


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: Annotated[bool, typer.Option(help="Restart on code changes.")] = False,
) -> None:
    """Run the web app."""
    uvicorn.run(
        "songelier.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def schema_upgrade() -> None:
    """Apply all schema migrations to the database."""
    settings = Settings.from_env()
    settings.ensure_dirs()
    engine = create_db_engine(settings)
    upgrade_schema(engine)
    engine.dispose()
    typer.echo(f"Database schema is up to date: {settings.database_path}")


@app.command()
def backup() -> None:
    """Back up the database now, for example before a Migration. Safe while
    the app runs. Backups also run every night at 03:30."""
    settings = Settings.from_env()
    settings.ensure_dirs()
    target = take_backup(settings)
    typer.echo(f"Backed up the database to {target}")


@app.command("clear-transcode-cache")
def clear_transcode_cache() -> None:
    """Wipe the transcode cache. Songs are converted again on their next play.
    Safe while the app runs. The cache is also tidied every night."""
    settings = Settings.from_env()
    settings.ensure_dirs()
    cleared = TranscodeCache(settings).clear()
    typer.echo(
        f"Cleared the transcode cache: {cleared.removed} copies, "
        f"{cleared.freed / 1_000_000:.1f} MB"
    )


@contextmanager
def _database(settings: Settings) -> Iterator[Session]:
    """The database, up to date. What goes wrong with Members is printed."""
    settings.ensure_dirs()
    engine = create_db_engine(settings)
    upgrade_schema(engine)
    try:
        with Session(engine) as db:
            yield db
    except (MemberError, PasswordError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    finally:
        engine.dispose()


def _print_link(settings: Settings, link: NewLink) -> None:
    typer.echo(
        f"They choose a password with this link, which works once, until"
        f" {link.expires_at:%Y-%m-%d %H:%M} UTC:\n"
    )
    typer.echo((settings.public_address or "") + link.path)
    if not settings.public_address:
        typer.echo("\nPut your instance's address in front of it.")


@app.command("create-member")
def create_member_command(
    username: str,
    password: Annotated[
        str | None,
        typer.Option(help="Set their password, for scripts, and print no link."),
    ] = None,
    email: Annotated[
        str | None,
        typer.Option(help="Their email address. Needed if the app sends mail."),
    ] = None,
    admin: Annotated[
        bool, typer.Option(help="Make the Member an Admin. The first one always is.")
    ] = False,
    color: Annotated[
        MemberColor | None,
        typer.Option(help="Their colour in the app. Picked for them if left out."),
    ] = None,
) -> None:
    """Create a Member, and print the invite link to send them. Use this to
    create the first Admin."""
    settings = Settings.from_env()
    with _database(settings) as db:
        email = check_email(email, needed=settings.mail is not None)
        member = create_member(
            db, username, password, admin=admin, color=color, email=email
        )
        link = make_link(db, member) if password is None else None
        db.commit()
        role = "an Admin" if member.admin else "a Member"
        typer.echo(f"Created {member.username}, {role}, colour {member.color}.")
        if link:
            _print_link(settings, link)


@app.command("reset-password")
def reset_password_command(username: str) -> None:
    """Print a link for a Member to choose a new password with, such as an
    Admin who is locked out. Their old one works until they use it."""
    settings = Settings.from_env()
    with _database(settings) as db:
        member = find_member(db, username)
        if member is None:
            raise MemberError(f"There is no Member called {username}.")
        link = make_link(db, member)
        db.commit()
        _print_link(settings, link)
