"""SQLite database connection module for ClariX."""

from pathlib import Path
import sqlite3

DB_PATH: Path = Path(__file__).resolve().parent / "clarix.db"


def get_connection() -> sqlite3.Connection:
    """Create and return a SQLite connection to the ClariX database."""
    connection: sqlite3.Connection | None = None
    try:
        connection = sqlite3.connect(DB_PATH)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
    except sqlite3.Error as exc:
        if connection is not None:
            connection.close()
        raise sqlite3.Error(
            f"Failed to connect to SQLite database at {DB_PATH}: {exc}"
        ) from exc


if __name__ == "__main__":
    conn: sqlite3.Connection | None = None
    try:
        conn = get_connection()
        result = conn.execute("SELECT 1").fetchone()
        if result is None or result[0] != 1:
            raise sqlite3.DatabaseError(f"Unexpected test query result: {result}")
        print(f"Database connection successful: {DB_PATH}")
        print(f"SELECT 1 result: {result[0]}")
    except sqlite3.Error as exc:
        print(f"Database connection error: {exc}")
        raise SystemExit(1) from exc
    finally:
        if conn is not None:
            conn.close()
            print("Database connection closed.")
