"""Tests for ClariX SQLAlchemy database initialization and sessions."""

from sqlalchemy import inspect, text

from clarix.database.models import Base
from clarix.database.session import (
    create_database_engine,
    create_database_session_factory,
    create_session_factory,
    initialize_database,
)


EXPECTED_TABLES = set(Base.metadata.tables.keys())


def test_database_engine_creates_parent_directory_and_enables_foreign_keys(
    tmp_path,
):
    database_path = tmp_path / "nested" / "clarix.db"
    engine = create_database_engine(database_path)

    try:
        assert database_path.parent.exists()

        with engine.connect() as connection:
            result = connection.execute(
                text("PRAGMA foreign_keys")
            ).scalar_one()

        assert result == 1
    finally:
        engine.dispose()


def test_initialize_database_creates_all_tables(tmp_path):
    database_path = tmp_path / "clarix.db"
    engine = create_database_engine(database_path)

    try:
        initialize_database(engine)

        actual_tables = set(inspect(engine).get_table_names())

        assert actual_tables == EXPECTED_TABLES
        assert len(actual_tables) == 8
    finally:
        engine.dispose()


def test_database_initialization_is_idempotent(tmp_path):
    engine = create_database_engine(tmp_path / "clarix.db")

    try:
        initialize_database(engine)
        initialize_database(engine)

        actual_tables = set(inspect(engine).get_table_names())

        assert actual_tables == EXPECTED_TABLES
    finally:
        engine.dispose()


def test_session_factory_can_execute_database_queries(tmp_path):
    engine = create_database_engine(tmp_path / "clarix.db")

    try:
        initialize_database(engine)
        session_factory = create_session_factory(engine)

        with session_factory() as session:
            result = session.execute(
                text("SELECT 1")
            ).scalar_one()

        assert result == 1
    finally:
        engine.dispose()


def test_complete_database_session_factory_initializes_database(
    tmp_path,
):
    database_path = tmp_path / "clarix.db"

    engine, session_factory = create_database_session_factory(
        database_path
    )

    try:
        assert database_path.exists()

        actual_tables = set(inspect(engine).get_table_names())
        assert actual_tables == EXPECTED_TABLES

        with session_factory() as session:
            result = session.execute(
                text("SELECT 1")
            ).scalar_one()

        assert result == 1
    finally:
        engine.dispose()