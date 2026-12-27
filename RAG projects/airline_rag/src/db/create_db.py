"""Create the SQLite airline database and apply schema.sql."""

from pathlib import Path
import sqlite3

# Resolve project paths relative to this file so the script works from any cwd.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "airline.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def create_database() -> None:
    """Create data/airline.db and execute all DDL statements in schema.sql."""
    # Step 1: Ensure the data/ directory exists.
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Step 2: Read the SQL schema definition.
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    # Step 3: Connect to SQLite, enable foreign keys, and run the schema script.
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)

    print(f"Database ready at: {DB_PATH}")
    print(f"Schema applied from: {SCHEMA_PATH}")


if __name__ == "__main__":
    create_database()
