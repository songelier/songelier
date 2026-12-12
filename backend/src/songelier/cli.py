"""The ``songelier`` command line, for Admin tasks run on the server."""

from typing import Annotated

import typer
import uvicorn
from sqlalchemy.orm import Session

from songelier import transcode_cache
from songelier.backup import take_backup
from songelier.db import create_db_engine, upgrade_schema
from songelier.members import MemberColor, MemberError, create_member
from songelier.settings import Settings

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
    cleared = transcode_cache.clear(settings)
    typer.echo(
        f"Cleared the transcode cache: {cleared.removed} copies, "
        f"{cleared.freed / 1_000_000:.1f} MB"
    )


@app.command("create-member")
def create_member_command(
    username: str,
    password: Annotated[
        str, typer.Option(prompt=True, hide_input=True, confirmation_prompt=True)
    ],
    admin: Annotated[
        bool, typer.Option(help="Make the Member an Admin. The first one always is.")
    ] = False,
    color: Annotated[
        MemberColor | None,
        typer.Option(help="Their colour in the app. Picked for them if left out."),
    ] = None,
) -> None:
    """Create a Member who can log in. Use this to create the first Admin."""
    settings = Settings.from_env()
    settings.ensure_dirs()
    engine = create_db_engine(settings)
    upgrade_schema(engine)
    try:
        with Session(engine) as db:
            member = create_member(db, username, password, admin=admin, color=color)
            db.commit()
            role = "an Admin" if member.admin else "a Member"
            typer.echo(f"Created {member.username}, {role}, colour {member.color}.")
    except MemberError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    finally:
        engine.dispose()
