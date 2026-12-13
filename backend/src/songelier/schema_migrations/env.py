"""Alembic environment for schema migrations.

The app passes its own connection through ``config.attributes``. When run
through the ``alembic`` command line (to create new revisions), the engine is
built from the app settings instead.
"""

from alembic import context
from sqlalchemy import Connection

from songelier.settings import Settings
from songelier.storage.db import create_db_engine
from songelier.storage.models import Base

config = context.config


def include_object(object, name, type_, reflected, compare_to) -> bool:  # noqa: A002
    """Leave the search index alone: it's made by hand (0005), and FTS5's
    own tables would otherwise look like tables to drop."""
    return not (type_ == "table" and name and name.startswith("track_search"))


def run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


connection = config.attributes.get("connection")
if connection is not None:
    run(connection)
else:
    with create_db_engine(Settings.from_env()).connect() as new_connection:
        run(new_connection)
