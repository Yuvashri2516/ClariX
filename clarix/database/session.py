"""SQLAlchemy engine, schema initialization and session factory."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event, inspect
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from clarix.database.db_connection import DB_PATH
from clarix.database.models import Base


def create_database_engine(
    database_path: str | Path = DB_PATH,
) -> Engine:
    """Create a SQLAlchemy engine for the persistent ClariX database."""

    path = Path(database_path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    database_url = URL.create(
        "sqlite",
        database=str(path),
    )

    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
        finally:
            cursor.close()

    return engine


def initialize_database(engine: Engine) -> None:
    """Create all missing tables defined in the ORM models."""

    Base.metadata.create_all(engine)


def create_session_factory(
    engine: Engine,
) -> sessionmaker[Session]:
    """Create a reusable SQLAlchemy session factory."""

    return sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )


def create_database_session_factory(
    database_path: str | Path = DB_PATH,
) -> tuple[Engine, sessionmaker[Session]]:
    """Initialize the database and return its engine and session factory."""

    engine = create_database_engine(database_path)

    try:
        initialize_database(engine)
        session_factory = create_session_factory(engine)
        return engine, session_factory
    except Exception:
        engine.dispose()
        raise


if __name__ == "__main__":
    engine, _ = create_database_session_factory()

    try:
        tables = inspect(engine).get_table_names()

        print(f"Database initialized: {DB_PATH}")
        print(f"Tables created: {len(tables)}")

        for table in tables:
            print(f"- {table}")
    finally:
        engine.dispose()