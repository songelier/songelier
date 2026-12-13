"""Database engine and schema migrations (SQLite in WAL mode)."""

from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event

from songelier.settings import Settings

SCHEMA_MIGRATIONS_DIR = Path(__file__).parents[1] / "schema_migrations"


def create_db_engine(settings: Settings) -> Engine:
    """Create an engine for the SQLite file, in WAL mode with foreign keys on."""
    # Errors end up in the log, and would name the values: API keys, hashes.
    # No limit on connections, as they cost SQLite next to nothing. The app has
    # more threads than SQLAlchemy's usual 15, and some wait for a conversion.
    engine = create_engine(
        f"sqlite:///{settings.database_path}", hide_parameters=True, max_overflow=-1
    )

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


def upgrade_schema(engine: Engine, revision: str = "head") -> None:
    """Apply schema migrations up to the latest (or the given revision).

    Foreign keys are off meanwhile, as SQLite asks for schema changes: a table
    is changed by copying it and dropping the old one, and that drop must not
    cascade into the tables pointing at it. They are checked before commit.
    """
    config = Config()
    config.set_main_option("script_location", str(SCHEMA_MIGRATIONS_DIR))
    with engine.connect() as connection:
        # Outside a transaction, where SQLite would ignore it.
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        try:
            with connection.begin():
                config.attributes["connection"] = connection
                command.upgrade(config, revision)
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").all()
                if broken:
                    raise RuntimeError(f"Schema migration broke foreign keys: {broken}")
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
